"""Checkpoint bounded real A3 collection windows through the A2 ASGI service."""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import SecretStr

from common.contracts.scouts import ScoutRequest
from scouts.collect import Collector, Settings
from tools.main import Settings as ToolsSettings
from tools.main import build_app


async def run(directory: Path) -> None:
    tools = build_app(ToolsSettings(gemini_key=SecretStr(""), agentops_url=None))
    transport = httpx.ASGITransport(app=tools)
    await asyncio.to_thread(directory.mkdir, parents=True, exist_ok=True)
    collector = Collector(Settings(tools_url="http://tools"), transport=transport)
    windows = [
        ("yc", slug, [], None, [slug], 1)
        for slug in [
            "fall-2026",
            "summer-2026",
            "spring-2026",
            "winter-2026",
            "fall-2025",
            "summer-2025",
            "spring-2025",
            "winter-2025",
            "summer-2024",
        ]
    ]
    windows.extend(
        ("hackernews", topic, [topic], date(2024, 1, 1), [], 6)
        for topic in ["database", "developer-tools", "security", "analytics", "education"]
    )
    windows.extend(
        ("github", topic, [topic], date(2024, 1, 1), [], 4)
        for topic in ["observability", "testing", "developer tools", "database"]
    )
    try:
        for source, name, queries, since, batches, pages in windows:
            target = directory / f"{source}-{name.replace(' ', '-')}.json"
            if target.exists():
                continue
            report = await collector.collect(
                ScoutRequest(
                    queries=queries or ["scheduled"], sources=[source], page_budget=pages,
                    run_id=f"a4_{source}_{uuid4().hex}",
                ),
                scheduled=not queries, since=since, batches=batches or None,
            )  # fmt: skip
            print(json.dumps({"window": target.stem, **report.summary()}), flush=True)
            if report.outcome != "complete" and any(
                key.rsplit(":", 1)[-1] in {"402", "429", "deferred", "deadline"}
                for key in report.errors
            ):
                continue
            if not report.fetched:
                continue
            temporary = target.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(
                    {
                        "summary": report.summary(),
                        "items": [item.model_dump(mode="json") for item in report.records],
                    }
                )
            )
            temporary.replace(target)
    finally:
        await collector.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging", type=Path)
    asyncio.run(run(parser.parse_args().staging))
