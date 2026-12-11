"""Read A4's corpus and write derived state in a separate schema in the KB DB."""

import json
from datetime import UTC, date, datetime
from hashlib import sha256

from pydantic import Field, SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from analyst.compute import Card, build
from common.service import ApiError
from common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="ANALYST_", extra="ignore", populate_by_name=True)
    fixture: bool = False
    database_url: SecretStr | None = None
    postgres_host: str | None = Field(None, validation_alias="POSTGRES_HOST")
    postgres_port: int = Field(5432, validation_alias="POSTGRES_PORT")
    postgres_user: str = Field("ideaval", validation_alias="POSTGRES_USER")
    postgres_password: SecretStr | None = Field(None, validation_alias="POSTGRES_PASSWORD")
    database: str = "kb"

    def url(self) -> URL | None:
        if self.database_url:
            return make_url(self.database_url.get_secret_value()).set(
                drivername="postgresql+psycopg"
            )
        if self.postgres_host:
            return URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                host=self.postgres_host,
                password=self.postgres_password.get_secret_value()
                if self.postgres_password
                else None,
                port=self.postgres_port,
                database=self.database,
            )
        return None


class Store:
    def __init__(self, url: URL) -> None:
        self.engine = create_engine(
            url,
            pool_size=2,
            max_overflow=0,
            pool_pre_ping=True,
            hide_parameters=True,
            connect_args={"connect_timeout": 3, "options": "-c statement_timeout=20000"},
        )

    def read(self) -> dict:
        with self.engine.connect() as conn:
            exists = conn.scalar(text("SELECT to_regclass('analyst.snapshot')"))
            if exists:
                # The last published snapshot is served while the next recompute runs: Scouts
                # move the KB version all the time. The payload names the version it was built from.
                payload = conn.scalar(text("SELECT payload FROM analyst.snapshot"))
                if payload:
                    return dict(payload)
        raise ApiError(503, "ANALYST_NOT_READY", "No Analyst snapshot is published yet")

    def recompute(self, as_of: date) -> dict:
        with (
            self.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn,
            conn.begin(),
        ):
            if not conn.scalar(text("SELECT pg_try_advisory_xact_lock(197331007)")):
                raise ApiError(409, "RECOMPUTE_BUSY", "Another Analyst recompute is running")
            # reading every card and chunk outlasts the 20 s limit meant for API reads
            conn.execute(text("SET LOCAL statement_timeout = 180000"))
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS analyst"))
            conn.execute(
                text("""
                CREATE TABLE IF NOT EXISTS analyst.snapshot (
                    slot boolean PRIMARY KEY CHECK (slot),
                    version bigint NOT NULL, payload jsonb NOT NULL
                )
            """)
            )
            version = conn.scalar(text("SELECT version FROM kb.index_state"))
            records = (
                conn.execute(
                    text("""
                SELECT c.id, c.card, x.embedding, primary_chunk.embedding::text AS summary, p.events
                FROM kb.cards c
                JOIN (SELECT card_id, avg(embedding)::text AS embedding
                      FROM kb.chunks GROUP BY card_id HAVING bool_or(position=0)) x
                     ON c.id=x.card_id
                JOIN kb.chunks primary_chunk ON primary_chunk.card_id=c.id
                     AND primary_chunk.position=0
                JOIN (SELECT card_id, jsonb_agg(jsonb_build_array(
                       source,item->'payload'->>'kind',item->'payload'->>'published_at')
                       ORDER BY source,external_id) AS events FROM kb.raw_items GROUP BY card_id) p
                       ON p.card_id=c.id
                ORDER BY c.id LIMIT 30001
            """)
                )
                .mappings()
                .all()
            )
            if len(records) > 30000:
                raise ValueError("A6 snapshot exceeds the 30,000-card recompute bound")
            cards = []
            all_sources: dict[str, int] = {}
            for row in records:
                doc = row["card"]
                events = []
                for source, kind, stamp in row["events"]:
                    all_sources[source] = all_sources.get(source, 0) + 1
                    if stamp:
                        try:
                            events.append((source, kind or "", date.fromisoformat(stamp[:10])))
                        except ValueError:
                            continue
                cards.append(
                    Card(
                        row["id"],
                        doc["name"],
                        doc["text"],
                        "complaint" in doc["niche_tags"],
                        json.loads(row["embedding"]),
                        tuple(events),
                        json.loads(row["summary"]),
                    )
                )
            report = build(cards, as_of)
            report["coverage"] = all_sources
            report["kb_version"] = f"kb-{version}"
            payload = json.dumps(report, sort_keys=True, separators=(",", ":"))
            conn.execute(
                text("""
                INSERT INTO analyst.snapshot VALUES(true,:version,CAST(:payload AS jsonb))
                ON CONFLICT(slot) DO UPDATE SET version=EXCLUDED.version, payload=EXCLUDED.payload
            """),
                {"version": version, "payload": payload},
            )
        return {
            "kb_version": report["kb_version"],
            "as_of": report["as_of"],
            "cards": len(cards),
            "niches": len(report["niches"]),
            "coverage": report["coverage"],
            "gaps": sum(len(item["gaps"]) for item in report["niches"].values()),
            "sha256": sha256(payload.encode()).hexdigest(),
        }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Recompute and atomically publish A6 analytics")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(UTC).date())
    args = parser.parse_args()
    url = Settings().url()
    if not url:
        raise SystemExit("Configure ANALYST_DATABASE_URL or POSTGRES_HOST")
    store = Store(url)
    try:
        print(json.dumps(store.recompute(args.as_of), sort_keys=True))
    finally:
        store.engine.dispose()


if __name__ == "__main__":
    main()
