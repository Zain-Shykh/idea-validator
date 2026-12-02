"""Compare an accepted retrieval baseline with a scored evaluation report."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

TOLERANCE = Decimal("0.02")
METRICS = ("recall@5", "mrr")


def regressions(baseline: dict, current: dict) -> dict[str, Decimal]:
    for report in (baseline, current):
        if not report.get("eligible_queries"):
            raise ValueError("Each report must have eligible judged queries")

    def read(report: dict, metric: str) -> Decimal:
        try:
            value = Decimal(str(report["macro"]["rrf_minilm"][metric]))
        except (KeyError, TypeError, ArithmeticError):
            raise ValueError(f"Missing or invalid hybrid+MiniLM {metric}") from None
        if not value.is_finite() or not 0 <= value <= 1:
            raise ValueError(f"Invalid hybrid+MiniLM {metric}")
        return value

    drops = {metric: read(baseline, metric) - read(current, metric) for metric in METRICS}
    return {metric: drop for metric, drop in drops.items() if drop > TOLERANCE}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    try:
        failures = regressions(
            json.loads(args.baseline.read_text()), json.loads(args.current.read_text())
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for metric, drop in failures.items():
        print(f"hybrid+MiniLM {metric} dropped by {drop} (limit {TOLERANCE})")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
