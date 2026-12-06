"""Generate blinded pools and score returned human judgments against frozen rankings."""

import argparse
import csv
import json
import math
from pathlib import Path
from time import monotonic
from typing import Any

import yaml

from common.contracts.kb import SearchRequest, SearchResult
from kb.models import OnnxModel
from kb.settings import Settings
from kb.snapshot import checksum
from kb.store import Store, execute, stable_json

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT.parents[1] / "data/snapshots/cards-20261129.jsonl.gz"
SHA = "3fdc92808fee625719a1601a8706fc5a32703bfe7840b867ceb30ab87bac041d"
INDEX = "kb-61"
METHODS = ("keyword", "vector", "rrf", "rrf_minilm")
POOL_DEPTH = 10


def unique_cards(rows: list[SearchResult]) -> list[SearchResult]:
    cards: dict[str, SearchResult] = {}
    for row in rows:
        cards.setdefault(row.card_id, row)
    return list(cards.values())


def metrics(ranked: list[str], relevant: set[str]) -> dict[str, float] | None:
    if not relevant:
        return None
    ranked = list(dict.fromkeys(ranked))
    dcg = sum(1 / math.log2(i + 2) for i, card in enumerate(ranked[:10]) if card in relevant)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(10, len(relevant))))
    return {
        "recall@5": len(set(ranked[:5]) & relevant) / len(relevant),
        "recall@10": len(set(ranked[:10]) & relevant) / len(relevant),
        "mrr": next((1 / rank for rank, card in enumerate(ranked, 1) if card in relevant), 0.0),
        "ndcg@10": dcg / ideal,
    }


def spreadsheet_text(value: str) -> str:
    # Protect spreadsheet users opening untrusted public source text.
    value = " ".join(value.split())
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def build_pool(store: Store, queries: list[dict], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in ("judgments.csv", "rankings.json")):
        raise ValueError("Use a fresh output directory to protect the judgment sheet")
    with store.engine.connect() as conn:
        receipt = execute(
            conn,
            "SELECT fingerprint FROM kb.ingestion_runs WHERE request_key=:key",
            {"key": f"seed:{SHA}"},
        ).scalar()
        if receipt != SHA or Store.index_version(conn) != INDEX:
            raise ValueError("Database must match the pinned A4 seed")
    mapping: dict[str, Any] = {"snapshot_sha256": SHA, "index": INDEX, "queries": {}}
    fields = (
        "query_id",
        "query",
        "filters",
        "relevance_rule",
        "card_id",
        "title",
        "excerpt",
        "source",
        "url",
        "relevant",
    )
    with (output / "judgments.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for query in queries:
            request = SearchRequest(query=query["query"], filters=query.get("filters", {}))
            started = monotonic()
            version, runs = store.rankings(request)
            if version != INDEX or set(runs) != set(METHODS):
                raise ValueError("Unexpected retrieval index or methods")
            per_method = {name: unique_cards(runs[name]) for name in METHODS}
            pool: dict[str, SearchResult] = {}
            for rows in per_method.values():
                for row in rows[:POOL_DEPTH]:
                    previous = pool.get(row.card_id)
                    if previous is None or row.evidence_id < previous.evidence_id:
                        pool[row.card_id] = row
            mapping["queries"][query["id"]] = {
                "query": request.query,
                "filters": request.filters.model_dump(mode="json"),
                "seconds_all_methods": round(monotonic() - started, 3),
                "pool": sorted(pool),
                "runs": {
                    name: [{"card_id": row.card_id, "evidence_id": row.evidence_id} for row in rows]
                    for name, rows in per_method.items()
                },
            }
            for card_id in sorted(pool):
                # Use the card's canonical display text independently of method or rank.
                card = store.get_card(card_id)
                writer.writerow(
                    {
                        "query_id": query["id"],
                        "query": request.query,
                        "filters": stable_json(query.get("filters", {})),
                        "relevance_rule": query["relevant"],
                        "card_id": card_id,
                        "title": spreadsheet_text(card.name),
                        "excerpt": spreadsheet_text(card.text[:1000]),
                        "source": card.source,
                        "url": card.url,
                        "relevant": "",
                    }
                )
    (output / "rankings.json").write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")


def score(mapping: dict, labels_file: Path, lenient: bool = False) -> dict:
    """``lenient`` is for the CI gate: a changed retrieval may pool cards nobody judged.

    Labels for cards outside the new pool are ignored and unlabelled pool cards count as not
    relevant (the usual pooled-evaluation rule). A person's baseline run keeps it strict.
    """
    queries = mapping["queries"]
    expected = {(qid, card) for qid, query in queries.items() for card in query["pool"]}
    labels: dict[tuple[str, str], str] = {}
    with labels_file.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            key = (row["query_id"], row["card_id"])
            label = row["relevant"].strip()
            if key in labels or label not in {"", "0", "1"}:
                raise ValueError(f"Duplicate or invalid judgment for {key}")
            if key not in expected:
                if lenient:
                    continue
                raise ValueError(f"Unexpected judgment for {key}")
            labels[key] = label
    per_query = {}
    aggregates: dict[str, dict[str, list[float]]] = {}
    for qid, query in queries.items():
        if not query["pool"]:
            per_query[qid] = {"status": "empty_pool"}
            continue
        if lenient:
            labels.update({(qid, card): labels.get((qid, card)) or "0" for card in query["pool"]})
        if any(not labels.get((qid, card)) for card in query["pool"]):
            per_query[qid] = {"status": "unjudged"}
            continue
        relevant = {card for card in query["pool"] if labels[(qid, card)] == "1"}
        if not relevant:
            per_query[qid] = {"status": "zero_relevant"}
            continue
        result = {}
        for method in METHODS:
            ranked = [row["card_id"] for row in query["runs"][method]]
            measured = metrics(ranked, relevant)
            assert measured is not None
            result[method] = measured
            for key, value in measured.items():
                aggregates.setdefault(method, {}).setdefault(key, []).append(value)
        per_query[qid] = {"status": "scored", "relevant": len(relevant), "metrics": result}
    return {
        "eligible_queries": sum(query["status"] == "scored" for query in per_query.values()),
        "per_query": per_query,
        "macro": {
            name: {key: sum(values) / len(values) for key, values in measures.items()}
            for name, measures in aggregates.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pool = sub.add_parser("pool")
    pool.add_argument("--queries", type=Path, default=ROOT / "queries.yaml")
    pool.add_argument("--only", nargs="+")
    pool.add_argument("--output", type=Path, required=True)
    grade = sub.add_parser("score")
    grade.add_argument("--rankings", type=Path, required=True)
    grade.add_argument("--judgments", type=Path, required=True)
    grade.add_argument("--lenient", action="store_true", help="CI gate: see score()")
    args = parser.parse_args()
    if args.command == "score":
        print(
            json.dumps(
                score(json.loads(args.rankings.read_text()), args.judgments, args.lenient), indent=2
            )
        )
        return
    if checksum(SNAPSHOT) != SHA:
        raise ValueError("Snapshot checksum differs from A4")
    queries = yaml.safe_load(args.queries.read_text())
    if args.only:
        selected = set(args.only)
        queries = [query for query in queries if query["id"] in selected]
        if {query["id"] for query in queries} != selected:
            raise ValueError("Unknown query ID")
    settings = Settings()
    url = settings.db_url()
    if url is None:
        raise SystemExit("Configure a seeded disposable KB_DATABASE_URL")
    store = Store(url, OnnxModel(settings.model_dir, offline=settings.offline_models))
    try:
        build_pool(store, queries, args.output)
    finally:
        store.engine.dispose()


if __name__ == "__main__":
    main()
