"""Make exactly one bounded live Scout page attempt per selected source through actual Tools."""

import argparse
import asyncio
import json
from uuid import uuid4

import httpx
from pydantic import SecretStr

from common.contracts.scouts import ScoutRequest
from scouts.collect import Collector, Settings
from tools.main import Settings as ToolsSettings
from tools.main import build_app as build_tools


async def smoke(sources: list[str]) -> None:
    tools = build_tools(ToolsSettings(gemini_key=SecretStr(""), agentops_url=None))
    transport = httpx.ASGITransport(tools)
    statuses: list[int] = []

    async def forward(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "tools" and request.url.path == "/fetch"
        reply = await transport.handle_async_request(request)
        statuses.append(reply.status_code)
        return reply

    collector = Collector(
        Settings(tools_url="http://tools"), transport=httpx.MockTransport(forward)
    )
    try:
        for source in sources:
            statuses.clear()
            report = await collector.collect(
                ScoutRequest(queries=["scheduled"], sources=[source], page_budget=1,
                             run_id=f"scout_live_{source}_{uuid4().hex}"),
                scheduled=True,
            )  # fmt: skip
            first = report.records[0] if report.records else None
            print(
                json.dumps(
                    {
                        "source": source,
                        "tools_http": statuses,
                        **report.summary(),
                        "provenance_fields": sorted(first.payload["provenance"]) if first else [],
                        "has_fetched_at": bool(first and first.fetched_at),
                        "with_published_at": sum(
                            "published_at" in row.payload for row in report.records
                        ),
                        "with_updated_at": sum(
                            "updated_at" in row.payload for row in report.records
                        ),
                    }
                )
            )
    finally:
        await collector.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("sources", nargs="+", choices=["hackernews", "github", "yc"])
    args = parser.parse_args()
    asyncio.run(smoke(list(dict.fromkeys(args.sources))))


if __name__ == "__main__":
    main()
