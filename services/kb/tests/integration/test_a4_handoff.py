"""Verify the A4 caller handoff against migrated pgvector."""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from common.contracts.core import IdeaCard
from common.contracts.kb import EvidenceResponse, SearchRequest, SearchResponse
from critic.services.kb import HttpKnowledgeBase as CriticKb
from kb.snapshot import export, seed
from services.kb.tests.integration.test_pgvector import (
    FixtureModel,
    app_for,
    client_for,
    post_ingest,
    raw,
)
from services.kb.tests.integration.test_pgvector import (
    migrated_url as migrated_url,
)
from services.kb.tests.integration.test_pgvector import (
    postgres_url as postgres_url,
)
from validators.services.tools import HttpKnowledgeBase as ValidatorsKb

pytestmark = pytest.mark.integration


async def test_issue_card_preserves_citation_provenance_and_similarity(migrated_url: URL) -> None:
    item = raw("issue:240", "Campus extension tracker", source="github")
    item.payload["kind"] = "issue"
    item.payload["published_at"] = "2026-11-01T04:00:00+00:00"
    item.fetched_at = datetime(2026, 11, 29, tzinfo=UTC)

    async with client_for(migrated_url, FixtureModel()) as client:
        result = await post_ingest(client, "issue", item)
        [card_id] = result.card_ids
        reply = await client.get(f"/cards/{card_id}")
        assert reply.status_code == 200
        card = IdeaCard.model_validate(reply.json())
        assert card.url == item.url
        assert card.published_at == datetime.fromisoformat(item.payload["published_at"])
        assert datetime.fromisoformat(reply.json()["fetched_at"]) == item.fetched_at
        assert "complaint" in card.niche_tags

        reply = await client.post(
            "/search", json={"query": "tracker", "k": 20, "filters": {"niches": ["complaint"]}}
        )
        assert reply.status_code == 200
        hits = SearchResponse.model_validate(reply.json()).results
        assert hits and all(hit.card_id == card_id for hit in hits)
        assert all(0 <= hit.score <= 1 for hit in hits)
        assert any(0.25 < hit.score <= 1 for hit in hits)

        [known, *other] = [hit.evidence_id for hit in hits]
        lookup_ids = [known, *other, *(f"card_missing#c{i}" for i in range(1_000 - len(hits)))]
        reply = await client.post("/evidence", json={"ids": lookup_ids})
        assert reply.status_code == 200
        evidence = EvidenceResponse.model_validate(reply.json())
        assert [hit.evidence_id for hit in evidence.items] == [known, *other]
        assert all(hit.url == item.url and len(hit.quote) <= 20_000 for hit in evidence.items)
        assert all(
            datetime.fromisoformat(row["retrieved_at"]) == item.fetched_at
            for row in reply.json()["items"]
        )
        assert len(evidence.missing) == 1_000 - len(hits)

    engine = create_engine(migrated_url)
    try:
        with engine.connect() as conn:
            stored = conn.scalar(
                text("SELECT item FROM kb.raw_items WHERE external_id='issue:240'")
            )
        assert stored["payload"]["provenance"] == item.payload["provenance"]
    finally:
        engine.dispose()


async def test_snapshot_seed_replay_keeps_every_id(migrated_url: URL, tmp_path: Path) -> None:
    # The fixture reserves this disposable database, and its sibling is deleted here.
    empty = migrated_url.set(database=migrated_url.database.removesuffix("_test") + "_seed_test")
    file = tmp_path / "cards.jsonl.gz"
    async with client_for(migrated_url, FixtureModel()) as client:
        result = await post_ingest(
            client,
            "snapshot",
            raw("1", "First snapshot item"),
            raw("2", "Second mentoring service"),
        )

    export(file, migrated_url)
    server = create_engine(empty.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        seed(file, empty)
        seed(file, empty)
        engine = create_engine(empty)
        try:
            with engine.connect() as conn:
                persisted = conn.scalars(text("SELECT id FROM kb.cards ORDER BY id")).all()
                assert persisted == sorted(result.card_ids)
                assert conn.scalar(text("SELECT count(*) FROM kb.ingestion_runs")) == 1
                assert conn.scalar(text("SELECT count(*) FROM kb.chunks")) >= 2
                assert conn.scalar(text("SELECT count(*) FROM kb.raw_items")) == 2
        finally:
            engine.dispose()
    finally:
        with server.connect() as conn:
            quoted = conn.dialect.identifier_preparer.quote(empty.database)
            conn.execute(text(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)"))
        server.dispose()


async def test_current_validators_and_critic_clients_read_real_kb(migrated_url: URL) -> None:
    app = app_for(migrated_url, FixtureModel())
    transport = httpx.ASGITransport(app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://kb") as ingest,
    ):
        validators = ValidatorsKb("http://kb", timeout_s=5, transport=transport)
        critic = CriticKb("http://kb", timeout_s=5, transport=transport)
        try:
            item = raw("issue:93", "Campus extension tracker", source="github")
            item.payload["kind"] = "issue"
            result = await post_ingest(ingest, "m9_m12", item)
            [card_id] = result.card_ids
            search = await validators.search(SearchRequest(query="tracker", k=5))
            assert search.results and all(hit.card_id == card_id for hit in search.results)
            m9_card = await validators.card(card_id)
            assert m9_card is not None and "complaint" in m9_card.niche_tags
            assert await critic.card(card_id) == m9_card
            citation = search.results[0].evidence_id
            evidence = await critic.evidence([citation, "card_missing#c0"])
            assert [item.evidence_id for item in evidence.items] == [citation]
            assert evidence.missing == ["card_missing#c0"]
        finally:
            await validators.client.aclose()
            await critic.aclose()
