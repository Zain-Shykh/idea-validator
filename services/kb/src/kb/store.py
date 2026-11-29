"""Transactional durable index and retrieval using PostgreSQL with pgvector."""

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import URL, CursorResult, RowMapping

from common.contracts.core import EvidenceItem, IdeaCard
from common.contracts.kb import (
    EvidenceResponse,
    IngestResponse,
    KbStats,
    RawItem,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from common.service import ApiError
from kb.models import Model, vector
from kb.records import excerpts, prepare

WRITE_LOCK = 197331006
EVIDENCE_FIELDS = """
    x.id, x.card_id, x.excerpt, c.card->>'source' AS source,
           c.card->>'url' AS url, c.card->>'fetched_at' AS fetched_at,
    c.card->>'name' AS name
"""
EVIDENCE_FROM = "FROM kb.chunks x JOIN kb.cards c ON c.id=x.card_id"
BASE_EVIDENCE = f"SELECT {EVIDENCE_FIELDS} {EVIDENCE_FROM}"
SIMILARITY = "1 - (x.embedding <=> CAST(:vector AS vector))"
SEARCH_EVIDENCE = f"SELECT {SIMILARITY} AS similarity, {EVIDENCE_FIELDS} {EVIDENCE_FROM}"


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return hashlib.sha256(stable_json(value).encode()).hexdigest()


def execute(conn: Connection, sql: str, values: dict[str, Any] | None = None) -> CursorResult[Any]:
    return conn.execute(text(sql), values or {})


def evidence(row: RowMapping) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=row["id"],
        card_id=row["card_id"],
        quote=row["excerpt"],
        source=row["source"],
        url=row["url"],
        retrieved_at=datetime.fromisoformat(row["fetched_at"]),
    )


class Store:
    def __init__(self, url: URL, model: Model) -> None:
        self.engine = create_engine(
            url,
            pool_size=4,
            max_overflow=0,
            hide_parameters=True,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5, "options": "-c statement_timeout=25000"},
        )
        self.model = model

    def ready(self) -> bool:
        with self.engine.connect() as conn:
            return int(execute(conn, "SELECT version FROM kb.index_state").scalar_one()) >= 0

    @staticmethod
    def index_version(conn: Connection) -> str:
        return f"kb-{execute(conn, 'SELECT version FROM kb.index_state').scalar_one()}"

    def ingest(self, items: list[RawItem], key: str | None) -> IngestResponse:
        request_hash = digest([item.model_dump(mode="json") for item in items])
        with self.engine.begin() as conn:
            execute(conn, "SELECT pg_advisory_xact_lock(:lock)", {"lock": WRITE_LOCK})
            if key:
                replay = (
                    execute(
                        conn,
                        """
                    SELECT fingerprint, result FROM kb.ingestion_runs WHERE request_key=:key
                """,
                        {"key": key},
                    )
                    .mappings()
                    .first()
                )
                if replay:
                    if replay["fingerprint"] != request_hash:
                        raise ApiError(409, "IDEMPOTENCY_CONFLICT", "Request key already used")
                    return IngestResponse.model_validate(replay["result"])
            report = self.index_items(conn, items)
            execute(
                conn,
                """
                INSERT INTO kb.ingestion_runs (request_key, fingerprint, result)
                VALUES (:key, :fingerprint, CAST(:result AS jsonb))
            """,
                {"key": key, "fingerprint": request_hash, "result": report.model_dump_json()},
            )
            return report

    def index_items(self, conn: Connection, items: list[RawItem]) -> IngestResponse:
        added = duplicates = dropped = 0
        ids: dict[str, None] = {}
        changed = False
        prepared = [(item, prepare(item)) for item in items]
        candidates = list(
            dict.fromkeys(
                chunk
                for _, record in prepared
                if record is not None
                for _, chunk in excerpts(record[2])
            )
        )
        candidates.sort(key=len)
        embedded: dict[str, str] = {}
        for start in range(0, len(candidates), 16):
            batch = candidates[start : start + 16]
            values = self.model.embed(batch)
            embedded.update((key, vector(value)) for key, value in zip(batch, values, strict=True))
        for item, normalized in prepared:
            if normalized is None:
                dropped += 1
                continue
            canonical, name_key, card = normalized
            identity = {"source": item.source, "external_id": item.external_id}
            persisted = (
                execute(
                    conn,
                    """
                SELECT r.card_id, r.fetched_at,
                    NOT EXISTS (SELECT 1 FROM kb.raw_items earlier
                        WHERE earlier.card_id=r.card_id
                          AND earlier.sequence<r.sequence) AS is_primary
                FROM kb.raw_items r WHERE r.source=:source AND r.external_id=:external_id
            """,
                    identity,
                )
                .mappings()
                .first()
            )
            if persisted and persisted["fetched_at"] >= item.fetched_at:
                duplicates += 1
                ids[persisted["card_id"]] = None
                continue
            chunks = excerpts(card)
            content_hash = digest(chunks)
            target = self.match(conn, canonical, name_key, card, persisted, embedded[chunks[0][1]])
            is_new = target is None
            if target:
                card = card.model_copy(update={"id": target["id"]})
            if is_new:
                taken = execute(
                    conn, "SELECT 1 FROM kb.cards WHERE id=:id", {"id": card.id}
                ).scalar()
                if taken:
                    raise ApiError(409, "CARD_ID_COLLISION", "Canonical card ID is already taken")
                added += 1
            else:
                duplicates += 1
            # The original primary citation owns the public URL and content.
            primary_revision = bool(persisted and persisted["is_primary"])
            if is_new or primary_revision:
                self.write_card(
                    conn, canonical, name_key, card, chunks, content_hash, target, embedded
                )
            execute(
                conn,
                """
                INSERT INTO kb.raw_items(source, external_id, card_id, item, fetched_at)
                VALUES (:source, :external_id, :card_id, CAST(:item AS jsonb), :fetched)
                ON CONFLICT (source, external_id) DO UPDATE
                    SET item=EXCLUDED.item, fetched_at=EXCLUDED.fetched_at,
                        ingested_at=clock_timestamp()
            """,
                {
                    **identity,
                    "card_id": card.id,
                    "item": item.model_dump_json(),
                    "fetched": item.fetched_at,
                },
            )
            ids[card.id] = None
            changed = True
        if changed:
            execute(conn, "UPDATE kb.index_state SET version=version+1")
        return IngestResponse(
            added=added, duplicates=duplicates, dropped=dropped, card_ids=list(ids)
        )

    def match(
        self,
        conn: Connection,
        canonical: str,
        name_key: str,
        card: IdeaCard,
        persisted: RowMapping | None,
        probe: str,
    ) -> RowMapping | None:
        if persisted:
            return (
                execute(conn, "SELECT * FROM kb.cards WHERE id=:id", {"id": persisted["card_id"]})
                .mappings()
                .one()
            )
        exact = (
            execute(
                conn,
                """
            SELECT * FROM kb.cards WHERE canonical_url=:url
            UNION ALL (SELECT * FROM kb.cards WHERE name_key=:name AND canonical_url<>:url
                       ORDER BY id LIMIT 1)
            LIMIT 1
        """,
                {"url": canonical, "name": name_key},
            )
            .mappings()
            .first()
        )
        if exact or len(card.text.split()) < 8:
            return exact
        return (
            execute(
                conn,
                """
            SELECT c.* FROM kb.chunks x JOIN kb.cards c ON c.id=x.card_id
            WHERE x.position=0 AND x.embedding <=> CAST(:probe AS vector) <= 0.05
            ORDER BY x.embedding <=> CAST(:probe AS vector), c.id LIMIT 1
        """,
                {"probe": probe},
            )
            .mappings()
            .first()
        )

    def write_card(
        self,
        conn: Connection,
        canonical: str,
        name_key: str,
        card: IdeaCard,
        chunks: list[tuple[int, str]],
        content_hash: str,
        target: RowMapping | None,
        embedded: Mapping[str, str],
    ) -> None:
        published = card.published_at
        execute(
            conn,
            """
            INSERT INTO kb.cards
                (id, canonical_url, name_key, card, published_at, niches, content_hash)
            VALUES(:id,:url,:name,CAST(:card AS jsonb),:published,:niches,:hash)
            ON CONFLICT (id) DO UPDATE SET name_key=EXCLUDED.name_key, card=EXCLUDED.card,
                published_at=EXCLUDED.published_at, niches=EXCLUDED.niches,
                content_hash=EXCLUDED.content_hash
        """,
            {
                "id": card.id,
                "url": canonical,
                "name": name_key,
                "card": card.model_dump_json(),
                "published": published.date() if isinstance(published, datetime) else published,
                "niches": card.niche_tags,
                "hash": content_hash,
            },
        )
        if target and target["content_hash"] == content_hash:
            return
        execute(conn, "DELETE FROM kb.chunks WHERE card_id=:id", {"id": card.id})
        for position, excerpt in chunks:
            execute(
                conn,
                """
                INSERT INTO kb.chunks(id,card_id,position,excerpt,embedding)
                VALUES(:id,:card,:pos,:excerpt,CAST(:embedding AS vector))
            """,
                {
                    "id": f"{card.id}#c{position}",
                    "card": card.id,
                    "pos": position,
                    "excerpt": excerpt,
                    "embedding": embedded[excerpt],
                },
            )

    def search(self, request: SearchRequest) -> SearchResponse:
        version, rankings = self.rankings(request)
        variant = "rrf_minilm" if request.rerank else "rrf"
        return SearchResponse(index_version=version, results=rankings[variant][: request.k])

    def rankings(self, request: SearchRequest) -> tuple[str, dict[str, list[SearchResult]]]:
        """Return full candidate rankings so evaluation and the API share the same code."""
        filters = request.filters
        if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
            raise ApiError(422, "INVALID_DATE_RANGE", "date_from must be on or before date_to")
        predicates = []
        values: dict[str, Any] = {
            "query": request.query,
            "vector": vector(self.model.embed([request.query], query=True)[0]),
        }
        for name, value, sql in (
            ("from_date", filters.date_from, "c.published_at >= :from_date"),
            ("to_date", filters.date_to, "c.published_at <= :to_date"),
            ("sources", filters.sources, "c.card->>'source' = ANY(CAST(:sources AS text[]))"),
            ("niches", filters.niches, "c.niches && CAST(:niches AS text[])"),
        ):
            if value is not None:
                values[name] = value
                predicates.append(sql)
        where = " AND ".join(predicates) or "TRUE"
        with self.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
            execute(conn, "SET LOCAL hnsw.iterative_scan = strict_order")
            version = self.index_version(conn)
            semantic = (
                execute(
                    conn,
                    f"""
                {SEARCH_EVIDENCE} WHERE {where}
                ORDER BY x.embedding <=> CAST(:vector AS vector) LIMIT 50
            """,
                    values,
                )
                .mappings()
                .all()
            )
            keyword = (
                execute(
                    conn,
                    f"""
                {SEARCH_EVIDENCE} WHERE {where}
                AND x.terms @@ websearch_to_tsquery('english', :query)
                ORDER BY ts_rank_cd(x.terms, websearch_to_tsquery('english', :query)) DESC,
                         x.id LIMIT 50
            """,
                    values,
                )
                .mappings()
                .all()
            )
        scores: dict[str, float] = defaultdict(float)
        rows = {}
        for ranking in (semantic, keyword):
            for position, row in enumerate(ranking, 1):
                scores[row["id"]] += 1 / (60 + position)
                rows[row["id"]] = row
        candidates = sorted(rows, key=lambda key: (-scores[key], key))
        reranked_candidates = candidates
        if request.rerank and candidates:
            head = candidates[:30]
            reranked = self.model.rerank(request.query, [rows[key]["excerpt"] for key in head])
            if len(reranked) != len(head) or not all(math.isfinite(score) for score in reranked):
                raise ValueError("Invalid reranker response")
            ranks = dict(zip(head, reranked, strict=True))
            reranked_candidates = (
                sorted(head, key=lambda key: (-ranks[key], -scores[key], key)) + candidates[30:]
            )
        ranked_ids = {
            "keyword": [row["id"] for row in keyword],
            "vector": [row["id"] for row in semantic],
            "rrf": candidates,
        }
        if request.rerank:
            ranked_ids["rrf_minilm"] = reranked_candidates
        results = {
            key: SearchResult(
                **evidence(row).model_dump(),
                score=max(0.0, min(1.0, row["similarity"])),
                card_name=row["name"],
            )
            for key, row in rows.items()
        }
        return version, {
            method: [results[key] for key in ids] for method, ids in ranked_ids.items()
        }

    def get_evidence(self, ids: list[str]) -> EvidenceResponse:
        with self.engine.connect() as conn:
            found = (
                execute(conn, BASE_EVIDENCE + " WHERE x.id = ANY(:ids)", {"ids": ids})
                .mappings()
                .all()
            )
        lookup = {row["id"]: evidence(row) for row in found}
        return EvidenceResponse(
            items=[lookup[key] for key in ids if key in lookup],
            missing=[key for key in ids if key not in lookup],
        )

    def get_card(self, card_id: str) -> IdeaCard:
        with self.engine.connect() as conn:
            data = execute(conn, "SELECT card FROM kb.cards WHERE id=:id", {"id": card_id}).scalar()
        if data is None:
            raise ApiError(404, "NOT_FOUND", "Card not found")
        data["fetched_at"] = datetime.fromisoformat(data["fetched_at"])
        published = data["published_at"]
        if published and "T" in published:
            data["published_at"] = datetime.fromisoformat(published)
        return IdeaCard.model_validate(data)

    def stats(self) -> KbStats:
        with self.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
            by_source = (
                execute(
                    conn,
                    """
                SELECT card->>'source' AS source, count(*) AS count,
                    100.0 * count(*) FILTER
                        (WHERE published_at BETWEEN CURRENT_DATE-90 AND CURRENT_DATE)
                        / NULLIF(count(published_at), 0) AS freshness
                FROM kb.cards GROUP BY 1
            """,
                )
                .mappings()
                .all()
            )
            niches = {
                row["niche"]: row["count"]
                for row in execute(
                    conn,
                    """
                    SELECT unnest(niches) AS niche, count(*) AS count FROM kb.cards GROUP BY 1
                """,
                ).mappings()
            }
            last = {
                row["source"]: row["latest"]
                for row in execute(
                    conn, "SELECT source, max(ingested_at) AS latest FROM kb.raw_items GROUP BY 1"
                ).mappings()
            }
            age = execute(
                conn,
                """
                SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY CURRENT_DATE-published_at)
                FROM kb.cards WHERE published_at <= CURRENT_DATE
            """,
            ).scalar()
            return KbStats(
                cards_by_source={row["source"]: row["count"] for row in by_source},
                cards_by_niche=niches,
                median_age_days=age,
                pct_fresh_90d_by_source={
                    row["source"]: row["freshness"]
                    for row in by_source
                    if row["freshness"] is not None
                },
                last_ingestion_by_source=last,
                kb_version=self.index_version(conn),
            )
