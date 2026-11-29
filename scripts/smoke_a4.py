"""Verify seeded citations from three sources through the current M3 KB client."""

import argparse
import asyncio
import json
from time import monotonic

from common.contracts.core import IdeaCard
from common.contracts.kb import (
    EvidenceResponse,
    KbStats,
    SearchFilters,
    SearchRequest,
    SearchResponse,
)
from orchestrator.services.downstream import Peers
from orchestrator.settings import OrchestratorSettings

QUERIES = {
    "github": "database backup testing",
    "hackernews": "developer tooling database",
    "yc": "database cloud analytics",
}


async def check(url: str) -> None:
    client = Peers(OrchestratorSettings(kb_url=url))
    try:
        stats = await client.request("kb", "GET", "/stats", response_model=KbStats)
        for source, query in QUERIES.items():
            started = monotonic()
            result = await client.request(
                "kb", "POST", "/search",
                body=SearchRequest(query=query, k=5, filters=SearchFilters(sources=[source])),
                response_model=SearchResponse,
            )  # fmt: skip
            elapsed = round(monotonic() - started, 2)
            if not result.results or result.index_version != stats.kb_version:
                raise RuntimeError(f"Missing results or moving index for {source}")
            ids = [item.evidence_id for item in result.results]
            evidence = await client.request(
                "kb", "POST", "/evidence", body={"ids": ids}, response_model=EvidenceResponse
            )
            if evidence.missing or [item.evidence_id for item in evidence.items] != ids:
                raise RuntimeError(f"Broken citation for {source}")
            top = result.results[0]
            card = await client.request(
                "kb", "GET", f"/cards/{top.card_id}", response_model=IdeaCard
            )
            if (card.id, card.source, card.url) != (top.card_id, source, top.url):
                raise RuntimeError(f"Broken card provenance for {source}")
            if not all(item.source == source and 0 <= item.score <= 1 for item in result.results):
                raise RuntimeError(f"Unexpected search match for {source}")
            print(
                json.dumps(
                    {
                        "seconds": elapsed,
                        "source": source,
                        "query": query,
                        "evidence_ids": ids,
                        "top_score": top.score,
                        "version": result.index_version,
                        "cards": stats.cards_by_source[source],
                    }
                ),
                flush=True,
            )
    finally:
        await client.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8006")
    asyncio.run(check(parser.parse_args().url))
