"""Stage, export and seed a portable, checksummed KB snapshot."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import monotonic

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from common.contracts.kb import RawItem
from kb.migrate import upgrade
from kb.models import (
    EMBEDDING_CHARS,
    EMBEDDING_MODEL,
    EMBEDDING_REVISION,
    RERANK_MODEL,
    RERANK_REVISION,
    OnnxModel,
)
from kb.settings import Settings
from kb.store import WRITE_LOCK, Store, digest, execute, stable_json

FORMAT = "idea-validator-kb-v1"
SOURCE_COUNTS = "SELECT card->>'source' AS source, count(*) AS count FROM kb.cards GROUP BY 1"
BATCH = 32
TABLES = {
    "cards": ("id", "canonical_url", "name_key", "card", "published_at", "niches", "content_hash"),
    "raw_items": ("source", "external_id", "card_id", "item", "fetched_at", "ingested_at"),
    "chunks": ("id", "card_id", "position", "excerpt", "embedding"),
}
CASTS = {
    "card": "jsonb",
    "item": "jsonb",
    "published_at": "date",
    "fetched_at": "timestamptz",
    "ingested_at": "timestamptz",
    "embedding": "vector",
}


def checksum(file: Path) -> str:
    with file.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def stage(directory: Path, store: Store, limit: int | None) -> None:
    seen = 0
    for file in sorted(directory.glob("*.json")):
        items = [RawItem.model_validate(row) for row in json.loads(file.read_text())["items"]]
        for start in range(0, len(items), BATCH):
            if limit is not None and seen >= limit:
                return
            batch = items[start : start + BATCH]
            key = "stage:" + digest([item.model_dump(mode="json") for item in batch])
            begin = monotonic()
            result = store.ingest(batch, key)
            seen += len(batch)
            print(
                stable_json(
                    {
                        "checkpoint": file.stem,
                        "offset": start,
                        "size": len(batch),
                        "added": result.added,
                        "duplicates": result.duplicates,
                        "dropped": result.dropped,
                        "seconds": round(monotonic() - begin, 2),
                    }
                ),
                flush=True,
            )


def export(file: Path, url: URL) -> None:
    engine = create_engine(url)
    temporary = file.with_suffix(".tmp")
    try:
        with (
            engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn,
            temporary.open("wb") as raw,
            gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as stream,
        ):
            counts = {
                row["source"]: row["count"] for row in execute(conn, SOURCE_COUNTS).mappings()
            }
            meta = {
                "format": FORMAT,
                "embedding": EMBEDDING_MODEL,
                "embedding_chars": EMBEDDING_CHARS,
                "embedding_revision": EMBEDDING_REVISION,
                "reranker": RERANK_MODEL,
                "reranker_revision": RERANK_REVISION,
                "source_counts": counts,
                "version": Store.index_version(conn),
            }
            stream.write((stable_json(meta) + "\n").encode())
            for table, columns in TABLES.items():
                fields = ", ".join(
                    f"{part}::text AS {part}" if part in CASTS and CASTS[part] != "jsonb" else part
                    for part in columns
                )
                ordering = "sequence" if table == "raw_items" else columns[0]
                result = execute(conn, f"SELECT {fields} FROM kb.{table} ORDER BY {ordering}")
                for row in result.mappings():
                    stream.write((stable_json({"table": table, **row}) + "\n").encode())
        temporary.replace(file)
        file.with_suffix(file.suffix + ".sha256").write_text(f"{checksum(file)}  {file.name}\n")
        print(stable_json(meta))
    finally:
        engine.dispose()


def seed(file: Path, url: URL) -> None:
    expected = file.with_suffix(file.suffix + ".sha256").read_text().split()[0]
    if checksum(file) != expected:
        raise ValueError("Snapshot checksum mismatch")
    upgrade(url)
    engine = create_engine(url)
    try:
        with engine.begin() as conn, gzip.open(file, "rt", encoding="utf-8") as stream:
            meta = json.loads(next(stream))
            if (meta["format"], meta["embedding"], meta["reranker"], meta["embedding_chars"]) != (
                FORMAT,
                EMBEDDING_MODEL,
                RERANK_MODEL,
                EMBEDDING_CHARS,
            ):
                raise ValueError("Incompatible KB snapshot")
            if (meta["embedding_revision"], meta["reranker_revision"]) != (
                EMBEDDING_REVISION,
                RERANK_REVISION,
            ):
                raise ValueError("Incompatible KB snapshot model revisions")
            execute(conn, "SELECT pg_advisory_xact_lock(:lock)", {"lock": WRITE_LOCK})
            key = f"seed:{expected}"
            receipt = execute(
                conn, "SELECT 1 FROM kb.ingestion_runs WHERE request_key=:key", {"key": key}
            ).scalar()
            if receipt:
                print(stable_json({"replayed": True, "added": 0, **meta}))
                return
            if execute(conn, "SELECT EXISTS (SELECT 1 FROM kb.cards)").scalar():
                raise ValueError("Seed requires an empty KB index")
            counts: Counter[str] = Counter()
            for line in stream:
                row = json.loads(line)
                table = row.pop("table")
                columns = TABLES[table]
                parameters = ", ".join(
                    f"CAST(:{part} AS {CASTS[part]})" if part in CASTS else f":{part}"
                    for part in columns
                )
                for part in ("card", "item"):
                    if part in row:
                        row[part] = stable_json(row[part])
                execute(
                    conn, f"INSERT INTO kb.{table}({', '.join(columns)}) VALUES ({parameters})", row
                )
                counts[table] += 1
            observed = {
                row["source"]: row["count"] for row in execute(conn, SOURCE_COUNTS).mappings()
            }
            if (
                observed != meta["source_counts"]
                or execute(
                    conn,
                    """
                SELECT EXISTS (SELECT 1 FROM kb.cards c WHERE NOT EXISTS
                               (SELECT 1 FROM kb.chunks x WHERE x.card_id=c.id AND x.position=0))
            """,
                ).scalar()
            ):
                raise ValueError("Snapshot coverage differs from its metadata")
            execute(
                conn,
                "UPDATE kb.index_state SET version=:version",
                {"version": int(meta["version"].removeprefix("kb-"))},
            )
            execute(
                conn,
                """
                INSERT INTO kb.ingestion_runs(request_key, fingerprint, result)
                VALUES (:key, :sha, CAST(:report AS jsonb))
            """,
                {"key": key, "sha": expected, "report": stable_json(dict(counts))},
            )
        print(
            stable_json({"replayed": False, "added": counts["cards"], **meta, "rows": dict(counts)})
        )
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("stage", "export", "seed"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    settings = Settings()
    url = settings.db_url()
    if url is None:
        raise SystemExit("Configure a KB database")
    if args.command == "seed":
        seed(args.path, url)
    elif args.command == "export":
        export(args.path, url)
    else:
        upgrade(url)
        store = Store(url, OnnxModel(settings.model_dir, offline=settings.offline_models))
        try:
            stage(args.path, store, args.limit)
        finally:
            store.engine.dispose()


if __name__ == "__main__":
    main()
