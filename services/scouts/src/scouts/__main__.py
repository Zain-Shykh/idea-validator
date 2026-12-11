"""Scheduled and operator-run Scout collection."""

import argparse
import asyncio
import json
import sys
from datetime import date
from uuid import uuid4

from common.contracts.scouts import ScoutRequest
from common.service import ApiError
from scouts.collect import Collector, Settings


async def collect(args: argparse.Namespace) -> int:
    settings = Settings()
    source = "hackernews" if args.source == "hn" else args.source
    collector = Collector(settings)
    try:
        report = await collector.collect(
            ScoutRequest(
                queries=args.query or ["scheduled"], sources=[source], page_budget=args.pages,
                run_id=args.run_id or f"scout_{source}_{uuid4().hex}",
            ),
            scheduled=not args.query,
            since=args.since,
            batches=args.batch,
        )  # fmt: skip
    except ApiError as exc:
        print(json.dumps({"error": exc.code}), file=sys.stderr)
        return 2
    finally:
        await collector.aclose()
    print(json.dumps(report.summary()), file=sys.stderr)
    if args.emit_raw:
        for record in report.records:
            print(record.model_dump_json())
    if report.receiver == "unavailable":
        return 1
    # Preserve partial data and avoid Kubernetes's retries during a source defer or policy stop.
    if report.fetched or report.budget_stopped:
        return 0
    return int(any(key.rsplit(":", 1)[-1] not in {"429", "451", "deferred", "circuit-open"}
                   for key in report.errors))  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", choices=["hn", "hackernews", "github", "yc", "stackexchange"], required=True
    )
    parser.add_argument("--query", action="append", help="override scheduled query")
    parser.add_argument("--since", type=date.fromisoformat)
    parser.add_argument("--batch", action="append", help="YC batch slug (repeatable)")
    parser.add_argument("--pages", type=int, default=6, choices=range(1, 21), metavar="1-20")
    parser.add_argument("--run-id")
    parser.add_argument("--emit-raw", action="store_true", help="write RawItem JSONL to stdout")
    args = parser.parse_args()
    if args.batch and args.source != "yc":
        parser.error("--batch applies to YC")
    raise SystemExit(asyncio.run(collect(args)))


if __name__ == "__main__":
    main()
