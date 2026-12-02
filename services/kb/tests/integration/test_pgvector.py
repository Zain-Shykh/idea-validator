"""A4 route and persistence tests against a disposable PostgreSQL/pgvector server.

Point KB_TEST_DATABASE_URL at a test database on a server where the account can
create databases. Each test creates and removes its own randomly named database.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from common.contracts.kb import (
    EvidenceResponse,
    IngestResponse,
    KbStats,
    RawItem,
    SearchFilters,
    SearchRequest,
    SearchResponse,
)
from common.contracts.scouts import ScoutRequest, ScoutResponse
from kb.main import build_app
from kb.migrate import upgrade
from kb.settings import Settings
from orchestrator.services.downstream import Peers
from orchestrator.settings import OrchestratorSettings
from scouts.collect import Collector
from scouts.collect import Settings as ScoutSettings
from scouts.main import build_app as build_scouts
from tools.main import Settings as ToolsSettings
from tools.main import build_app as build_tools
from tools.policy import PublicHttps

pytestmark = pytest.mark.integration


class FixtureModel:
    def __init__(self) -> None:
        self.fail = False
        self.rerank_calls = 0

    def embed(self, passages: list[str], *, query: bool = False) -> list[list[float]]:
        if self.fail:
            raise RuntimeError("fixture embedding unavailable")
        vectors = []
        for passage in passages:
            vector = [
                1.0,
                float("tracker" in passage.lower()),
                float("mentoring" in passage.lower()),
            ] + [0.0] * 381
            if not query:
                identity = sha256(passage.splitlines()[0].encode()).digest()
                vector[3 + int.from_bytes(identity[:4], "big") % 381] = 4.0
            vectors.append(vector)
        return vectors

    def rerank(self, query: str, passages: list[str]) -> list[float]:
        self.rerank_calls += 1
        return [float(query.lower() in passage.lower()) for passage in passages]


@pytest.fixture
def postgres_url() -> Iterator[URL]:
    configured = os.getenv("KB_TEST_DATABASE_URL")
    if not configured:
        pytest.skip("KB_TEST_DATABASE_URL is not set")
    url = make_url(configured)
    assert url.database and url.database.endswith("_test"), "use a disposable test server"
    database = f"idea_validator_kb_{uuid4().hex[:16]}_test"
    server = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database}"'))
        try:
            yield url.set(database=database)
        finally:
            with server.connect() as connection:
                connection.execute(text(f'DROP DATABASE "{database}" WITH (FORCE)'))
    finally:
        server.dispose()


@pytest.fixture
def migrated_url(postgres_url: URL) -> URL:
    upgrade(postgres_url)
    return postgres_url


def app_for(url: URL, model: FixtureModel) -> FastAPI:
    settings = Settings(database_url=SecretStr(url.render_as_string(hide_password=False)))
    return build_app(settings, model=model)


@asynccontextmanager
async def client_for(url: URL, model: FixtureModel) -> AsyncIterator[httpx.AsyncClient]:
    app = app_for(url, model)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app, raise_app_exceptions=False),
            base_url="http://kb",
        ) as client,
    ):
        yield client


def raw(
    external_id: str,
    title: str,
    *,
    source: str = "hackernews",
    url: str | None = None,
    now: datetime | None = None,
    published_at: str | None = None,
    niches: list[str] | None = None,
) -> RawItem:
    now = now or datetime.now(UTC)
    source_url = {
        "hackernews": "https://hn.algolia.com/api/v1/search_by_date?query=fixture",
        "github": "https://api.github.com/search/repositories?q=fixture",
        "yc": "https://yc-oss.github.io/api/batches/fall-2026.json",
    }[source]
    payload = {
        "title": title,
        "text": f"{title} is an independent project with a public demonstration.",
        "kind": "story",
        "provenance": {
            "requested_url": source_url,
            "content_location": source_url,
            "injection_flags": 0,
        },
    }
    if published_at:
        payload["published_at"] = published_at
    if niches:
        payload["niche_tags"] = niches
    return RawItem(
        source=source,
        external_id=external_id,
        url=url or f"https://example.org/{external_id}",
        payload=payload,
        fetched_at=now,
    )


def wire(*items: RawItem) -> list[dict]:
    return [item.model_dump(mode="json") for item in items]


async def post_ingest(client: httpx.AsyncClient, key: str, *items: RawItem) -> IngestResponse:
    response = await client.post(
        "/ingest", json=wire(*items), headers={"Idempotency-Key": f"scout:{key}"}
    )
    assert response.status_code == 200, response.text
    return IngestResponse.model_validate(response.json())


async def stats(client: httpx.AsyncClient) -> KbStats:
    response = await client.get("/stats")
    assert response.status_code == 200, response.text
    return KbStats.model_validate(response.json())


def test_migrate_empty_and_preserve_an_existing_database(postgres_url: URL) -> None:
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            connection.execute(text("CREATE SCHEMA other_service"))
            connection.execute(text("CREATE TABLE other_service.sentinel (id integer PRIMARY KEY)"))
            connection.execute(text("INSERT INTO other_service.sentinel VALUES (7)"))
        upgrade(postgres_url)
        upgrade(postgres_url)
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT id FROM other_service.sentinel")) == 7
            assert connection.scalar(
                text("SELECT extname FROM pg_extension WHERE extname='vector'")
            )
            assert connection.scalar(text("SELECT to_regclass('kb.cards')::text")) == "kb.cards"
            assert connection.scalar(text("SELECT to_regclass('kb.chunks')::text")) == "kb.chunks"
    finally:
        engine.dispose()


async def test_durable_idempotency_survives_kb_restart(migrated_url: URL) -> None:
    model = FixtureModel()
    item = raw("101", "Bug tracker dashboard")
    async with client_for(migrated_url, model) as client:
        first = await post_ingest(client, "original", item)
        assert (first.added, first.duplicates, first.dropped) == (1, 0, 0)
        assert len(first.card_ids) == 1
        first_stats = await stats(client)
    async with client_for(migrated_url, model) as restarted:
        assert await post_ingest(restarted, "original", item) == first
        conflict = await restarted.post(
            "/ingest", json=wire(item.model_copy(update={"url": "https://example.org/new"})),
            headers={"Idempotency-Key": "scout:original"},
        )  # fmt: skip
        assert conflict.status_code == 409
        duplicate = await post_ingest(restarted, "redelivery", item)
        assert (duplicate.added, duplicate.duplicates, duplicate.dropped) == (0, 1, 0)
        assert duplicate.card_ids == first.card_ids
        second_stats = await stats(restarted)
        assert first_stats.cards_by_source == second_stats.cards_by_source == {"hackernews": 1}
        assert first_stats.kb_version == second_stats.kb_version


async def test_concurrent_ingests_give_one_card(migrated_url: URL) -> None:
    model = FixtureModel()
    item = raw("201", "Mentoring service")
    async with client_for(migrated_url, model) as first, client_for(migrated_url, model) as second:
        left, right = await asyncio.gather(
            post_ingest(first, "left", item), post_ingest(second, "right", item)
        )
        assert left.added + right.added == 1
        assert left.duplicates + right.duplicates == 1
        assert left.card_ids == right.card_ids
        assert (await stats(first)).cards_by_source == {"hackernews": 1}


async def test_failed_indexing_can_retry_same_key(migrated_url: URL) -> None:
    model = FixtureModel()
    first = raw("301", "Issue tracker")
    second = raw("302", "Mentoring platform")
    async with client_for(migrated_url, model) as client:
        model.fail = True
        response = await client.post(
            "/ingest", json=wire(first, second), headers={"Idempotency-Key": "scout:retry"},
        )  # fmt: skip
        assert response.is_server_error
        assert (await stats(client)).cards_by_source == {}
        model.fail = False
        result = await post_ingest(client, "retry", first, second)
        assert (result.added, result.duplicates, result.dropped) == (2, 0, 0)
        assert len(set(result.card_ids)) == 2


async def test_interrupted_sql_index_write_rolls_back_cards_and_receipt(migrated_url: URL) -> None:
    """Reject an indexed excerpt after cards and the first chunk were attempted."""
    engine = create_engine(migrated_url)
    item = raw("390", "Rollback tracker")
    item.payload["text"] = "This chapter has the rollback marker. " * 45
    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                CREATE FUNCTION kb.test_reject_second_chunk() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.position > 0 THEN
                        RAISE EXCEPTION 'simulated chunk write failure';
                    END IF;
                    RETURN NEW;
                END
                $$
            """)
            )
            connection.execute(
                text("""
                CREATE TRIGGER test_reject_second_chunk BEFORE INSERT ON kb.chunks
                FOR EACH ROW EXECUTE FUNCTION kb.test_reject_second_chunk()
            """)
            )
        async with client_for(migrated_url, FixtureModel()) as client:
            interrupted = await client.post(
                "/ingest", json=wire(item), headers={"Idempotency-Key": "scout:rollback"}
            )
            assert interrupted.is_server_error
            with engine.begin() as connection:
                assert connection.scalar(text("SELECT count(*) FROM kb.cards")) == 0
                assert connection.scalar(text("SELECT count(*) FROM kb.raw_items")) == 0
                assert connection.scalar(text("SELECT count(*) FROM kb.chunks")) == 0
                assert connection.scalar(text("SELECT count(*) FROM kb.ingestion_runs")) == 0
                connection.execute(text("DROP TRIGGER test_reject_second_chunk ON kb.chunks"))
            result = await post_ingest(client, "rollback", item)
            assert result.added == 1 and len(result.card_ids) == 1
    finally:
        engine.dispose()


async def test_combined_filters_evidence_update_and_unavailable_vectors(migrated_url: URL) -> None:
    model = FixtureModel()
    now = datetime.now(UTC)
    publication = (now - timedelta(days=30)).date()
    target = raw(
        "401", "Bug tracker dashboard", published_at=publication.isoformat(),
        niches=["developer_tools"], now=now,
    )  # fmt: skip
    wrong_source = raw(
        "repo:402", "Public bug tracker", source="github", published_at=publication.isoformat(),
        niches=["developer_tools"], now=now,
    )  # fmt: skip
    wrong_niche = raw(
        "403", "Mentoring project", published_at=publication.isoformat(), niches=["education"],
    )  # fmt: skip
    unknown_date = raw("404", "Community tracker", niches=["developer_tools"], now=now)
    async with client_for(migrated_url, model) as client:
        result = await post_ingest(client, "mixed", target, wrong_source, wrong_niche, unknown_date)
        assert result.added == 4
        summary = await stats(client)
        assert summary.cards_by_source == {"github": 1, "hackernews": 3}
        assert summary.cards_by_niche["developer_tools"] == 3
        assert summary.median_age_days == pytest.approx(30, abs=1)
        query = SearchRequest(
            query="tracker", k=10,
            filters=SearchFilters(sources=["hackernews"], niches=["developer_tools"],
                                  date_from=publication, date_to=publication),
        )  # fmt: skip
        response = await client.post("/search", json=query.model_dump(mode="json"))
        assert response.status_code == 200, response.text
        hits = SearchResponse.model_validate(response.json()).results
        assert hits and {hit.card_id for hit in hits} == {result.card_ids[0]}
        assert model.rerank_calls == 1
        evidence_id = f"{result.card_ids[0]}#c0"
        updated = target.model_copy(
            update={"fetched_at": now + timedelta(minutes=1),
                    "payload": {**target.payload, "title": "New bug tracker dashboard",
                                "text": "New bug tracker dashboard for developer teams."}},
        )  # fmt: skip
        update_result = await post_ingest(client, "update", updated)
        assert update_result.card_ids == [result.card_ids[0]]
        assert update_result.added == 0
        detail = await client.post("/evidence", json={"ids": [evidence_id, "card_missing#c0"]})
        assert detail.status_code == 200, detail.text
        evidence = EvidenceResponse.model_validate(detail.json())
        assert evidence.missing == ["card_missing#c0"]
        assert evidence.items[0].evidence_id == evidence_id
        assert evidence.items[0].url == target.url
        assert "New bug tracker dashboard" in evidence.items[0].quote
        assert (await stats(client)).kb_version != summary.kb_version
        empty_query = query.model_copy(update={"filters": SearchFilters(sources=["yc"])})
        empty = await client.post("/search", json=empty_query.model_dump(mode="json"))
        assert SearchResponse.model_validate(empty.json()).results == []
        model.fail = True
        unavailable = await client.post("/search", json=query.model_dump(mode="json"))
        assert unavailable.status_code in {200, 503}
        if unavailable.is_success:
            fallback = SearchResponse.model_validate(unavailable.json())
            assert fallback.results and all(hit.card_id == result.card_ids[0] for hit in fallback)


async def test_scouts_tools_kb_and_m3_search(migrated_url: URL) -> None:
    kb = app_for(migrated_url, FixtureModel())
    kb_transport = httpx.ASGITransport(kb)
    hops = []

    def source(request: httpx.Request) -> httpx.Response:
        assert request.headers["Host"] == "hn.algolia.com"
        hops.append("approved upstream fixture")
        return httpx.Response(200, json={
            "hits": [{"objectID": "555", "title": "Bug tracker for volunteers",
                      "story_text": "A tracker for volunteer issue triage.",
                      "url": "https://example.org/volunteer-tracker",
                      "created_at": "2026-11-28T02:00:00Z"}],
            "nbPages": 1,
        })  # fmt: skip

    async def resolve(_: str) -> list[str]:
        return ["8.8.8.8"]

    tools = build_tools(
        ToolsSettings(gemini_key=SecretStr(""), agentops_url=None),
        http=PublicHttps(resolve, httpx.MockTransport(source)),
    )
    tools_transport = httpx.ASGITransport(tools)
    scout_settings = ScoutSettings(
        tools_url="http://tools", kb_url="http://kb", publish_enabled=True, agentops_url=None,
    )  # fmt: skip

    async def forward_tools(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "tools" and request.url.path == "/fetch"
        hops.append("Tools")
        return await tools_transport.handle_async_request(request)

    async def receive(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "kb" and request.url.path == "/ingest"
        assert request.headers["Idempotency-Key"] == "scout:run_a4_e2e"
        hops.append("KB")
        return await kb_transport.handle_async_request(request)

    collector = Collector(
        scout_settings, transport=httpx.MockTransport(forward_tools),
        receiver_transport=httpx.MockTransport(receive),
    )  # fmt: skip
    scout_app = build_scouts(scout_settings, collector=collector)
    scout_transport = httpx.ASGITransport(scout_app)

    async def forward_peer(request: httpx.Request) -> httpx.Response:
        if request.url.host == "scouts":
            hops.append("Scouts")
            return await scout_transport.handle_async_request(request)
        assert request.url.host == "kb"
        return await kb_transport.handle_async_request(request)

    peers = Peers(
        OrchestratorSettings(scouts_url="http://scouts", kb_url="http://kb"),
        httpx.MockTransport(forward_peer),
    )
    try:
        async with kb.router.lifespan_context(kb):
            request = ScoutRequest(
                queries=["volunteer tracker"], sources=["hackernews"], page_budget=1,
                run_id="run_a4_e2e",
            )  # fmt: skip
            result = await peers.request(
                "scouts", "POST", "/scout", body=request, response_model=ScoutResponse,
                retry=False,
            )  # fmt: skip
            assert hops == ["Scouts", "Tools", "approved upstream fixture", "KB"]
            assert result.fetched == 1 and len(result.ingested_card_ids) == 1
            repeated = await peers.request(
                "scouts", "POST", "/scout", body=request, response_model=ScoutResponse,
                retry=False,
            )  # fmt: skip
            assert repeated == result
            got = await peers.request(
                "kb", "POST", "/search", body=SearchRequest(query="volunteer tracker"),
                response_model=SearchResponse,
            )  # fmt: skip
            hit = next(row for row in got.results if row.card_id in result.ingested_card_ids)
            evidence = await peers.request(
                "kb", "POST", "/evidence", body={"ids": [hit.evidence_id]},
                response_model=EvidenceResponse,
            )  # fmt: skip
            assert evidence.items[0].url == "https://example.org/volunteer-tracker"
            assert not evidence.missing
            index_stats = await peers.request("kb", "GET", "/stats", response_model=KbStats)
            assert index_stats.cards_by_source == {"hackernews": 1}
    finally:
        await peers.aclose()
        await collector.aclose()
