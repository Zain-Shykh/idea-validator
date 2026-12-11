"""A3 contract, caller and upstream fixtures."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import SecretStr

from common.contracts.kb import RawItem
from common.contracts.scouts import ScoutRequest, ScoutResponse
from kb.main import build_app as build_kb
from kb.settings import Settings as KbSettings
from orchestrator.services.downstream import Peers
from orchestrator.settings import OrchestratorSettings
from scouts.collect import Collector, Settings
from scouts.connectors import Provenance, make_plan, normalise
from scouts.main import build_app
from tools.main import Settings as ToolsSettings
from tools.main import build_app as build_tools
from tools.policy import PublicHttps, Sources
from tools.state import Charge

SOURCES_CONFIG = yaml.safe_load(Path("config/sources.yaml").read_text())
SCOUT_SCHEMA = json.loads(Path("libs/common/schemas/scouts.ScoutResponse.json").read_text())
STAMP = datetime(2026, 11, 29, tzinfo=UTC)
HN = {"objectID": "12", "title": "Notes", "url": "https://example.org/notes",
      "created_at": "2026-11-28T02:00:00Z", "story_text": "An actual excerpt"}  # fmt: skip
GH = {"id": 12, "full_name": "owner/repo", "html_url": "https://github.com/owner/repo",
      "private": False, "created_at": "2026-11-22T00:00:00Z",
      "updated_at": "2026-11-28T00:00:00Z", "description": "Some tools"}  # fmt: skip
ISSUE = {"id": 12, "title": "Feature", "html_url": "https://github.com/owner/repo/issues/1",
         "body": "A feature request"}  # fmt: skip
YC = {"id": 15, "name": "A Company", "url": "https://www.ycombinator.com/companies/fixture",
      "website": "https://example.org/firm", "one_liner": "Product notes",
      "launched_at": "2026-10-01"}  # fmt: skip


async def no_sleep(_: float) -> None:
    return


def request(*sources: str, budget: int = 6, run_id: str = "run_a3") -> ScoutRequest:
    return ScoutRequest(queries=["notes"], sources=list(sources), page_budget=budget, run_id=run_id)


def response(body: object, location: str | None = None) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"Content-Location": location} if location else None,
        json={
            "status": 200,
            "content": json.dumps(body),
            "sanitised": True,
            "injection_flags": 2,
            "from_cache": False,
            "fetched_at": STAMP.isoformat(),
        },
    )


def upstream_payload(url: httpx.URL) -> object:
    if "/issues" in url.path:
        return {"items": [ISSUE], "total_count": 1}
    if "/repositories" in url.path:
        return {"items": [GH], "total_count": 1}
    if "/batches/" in url.path:
        return [YC]
    return {"hits": [HN], "nbPages": 1}


def collector(
    serve: Callable[[httpx.Request], httpx.Response],
    receiver: httpx.AsyncBaseTransport | None = None,
) -> Collector:
    return Collector(
        Settings(
            tools_url="http://tools", kb_url="http://kb", publish_enabled=receiver is not None
        ),
        transport=httpx.MockTransport(serve),
        receiver_transport=receiver,
        sleep=no_sleep,
    )


def assert_tools_call(req: httpx.Request) -> dict:
    assert req.url.host == "tools" and req.url.path == "/fetch" and req.method == "POST"
    body = json.loads(req.content)
    assert body["mode"] == "json"
    return body


async def test_plans_use_actual_a2_policy() -> None:
    policy = Sources.model_validate(SOURCES_CONFIG)
    scout = collector(Mock())
    try:
        for source in ("hackernews", "github", "yc"):
            for scheduled in (False, True):
                pages = make_plan(
                    source, ["launch developer tools"], scout.policy,
                    scheduled=scheduled, since=date(2026, 11, 1),
                )  # fmt: skip
                for page in pages:
                    assert policy.check(source, page.url)[1].scheme == "https"
        scheduled_hn = make_plan("hackernews", ["x"], scout.policy, scheduled=True)
        assert httpx.URL(scheduled_hn[0].url).params["tags"] == "show_hn"
        assert "repositories" in make_plan("github", ["x"], scout.policy)[0].url
        assert "issues" in make_plan("github", ["x"], scout.policy)[1].url
    finally:
        await scout.aclose()


@pytest.mark.parametrize(
    ("source", "row", "expected", "date_value"),
    [
        ("hackernews", HN, "12", "2026-11-28T02:00:00+00:00"),
        ("github", GH, "repo:12", "2026-11-22T00:00:00+00:00"),
        ("yc", YC, "15", "2026-10-01"),
    ],
)
async def test_native_identity_timestamps_and_provenance(source, row, expected, date_value) -> None:
    scout = collector(Mock())
    page = make_plan(source, ["notes"], scout.policy)[0]
    later = datetime(2026, 11, 30, tzinfo=UTC)
    try:
        original = normalise(page, row, Provenance(STAMP, page.url, 2))
        again = normalise(page, row, Provenance(later, None, 0))
        assert original and again and original.external_id == again.external_id == expected
        assert original.payload["published_at"] == date_value
        assert original.fetched_at == STAMP and again.fetched_at == later
        assert original.payload["provenance"]["injection_flags"] == 2
        assert original.payload["provenance"]["content_location"] == page.url
        assert normalise(page, {}, Provenance(STAMP, None, 0)) is None
    finally:
        await scout.aclose()


async def test_empty_malformed_duplicate_and_distinct_items() -> None:
    def serve(req):
        body = assert_tools_call(req)
        if body["connector"] == "hackernews":
            if httpx.URL(body["url"]).params["tags"] == "ask_hn":
                return response({"hits": [], "nbPages": 0})
            return response({"hits": [HN, HN, {}, {**HN, "objectID": "13"}], "nbPages": 1})
        if body["connector"] == "yc":
            return response([])
        return response(upstream_payload(httpx.URL(body["url"])))

    scout = collector(serve)
    try:
        report = await scout.collect(request("hackernews", "github", "yc", budget=5))
        keys = {(item.source, item.external_id) for item in report.records}
        assert keys == {("hackernews", "12"), ("hackernews", "13"),
                        ("github", "repo:12"), ("github", "issue:12")}  # fmt: skip
        assert report.fetched == 5 and report.duplicates == 1 and report.dropped == 1
    finally:
        await scout.aclose()


async def test_real_caller_scouts_tools_chain_and_402_global_stop() -> None:
    calls = []

    def source(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "8.8.8.8"
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        calls.append(req.headers["Host"])
        return httpx.Response(200, json={"hits": [HN], "nbPages": 1})

    async def resolver(_: str) -> list[str]:
        return ["8.8.8.8"]

    tools = build_tools(
        ToolsSettings(gemini_key=SecretStr(""), agentops_url=None),
        http=PublicHttps(resolver, httpx.MockTransport(source)),
    )
    tools.state.ledger.runs["run_a3"] = Charge(pages=19)
    settings = Settings(tools_url="http://tools", agentops_url=None)
    tools_transport = httpx.ASGITransport(tools)

    async def forward_tool(req):
        assert_tools_call(req)
        return await tools_transport.handle_async_request(req)

    scout = Collector(settings, transport=httpx.MockTransport(forward_tool), sleep=no_sleep)
    scouts_app = build_app(settings, collector=scout)
    scout_transport = httpx.ASGITransport(scouts_app)
    headers = []

    async def forward_scout(req):
        assert req.url.host == "scouts" and req.url.path == "/scout"
        reply = await scout_transport.handle_async_request(req)
        headers.append(reply.headers)
        return reply

    peers = Peers(
        OrchestratorSettings(scouts_url="http://scouts"),
        httpx.MockTransport(forward_scout),
    )
    try:
        result = await peers.request(
            "scouts", "POST", "/scout", body=request("hackernews", "github", "yc"),
            response_model=ScoutResponse, retry=False,
        )  # fmt: skip
        assert result == ScoutResponse(fetched=1, ingested_card_ids=[])
        Draft202012Validator(SCOUT_SCHEMA).validate(result.model_dump())
        assert calls == ["hn.algolia.com"]
        assert headers[0]["X-Scout-Outcome"] == "budget-stopped"
        assert headers[0]["X-Scout-Collected"] == "1"
    finally:
        await peers.aclose()
        await scout.aclose()


@pytest.mark.parametrize("status", [451, 502, 504])
async def test_partial_source_failure_keeps_other_source(status: int) -> None:
    def serve(req):
        body = assert_tools_call(req)
        if body["connector"] == "hackernews":
            return httpx.Response(status)
        return response(upstream_payload(httpx.URL(body["url"])))

    scout = collector(serve)
    try:
        report = await scout.collect(request("hackernews", "github", budget=2))
        assert report.errors == {f"hackernews:{status}": 1}
        assert report.outcome == "partial"
        assert report.records[0].external_id == "repo:12"
    finally:
        await scout.aclose()


@pytest.mark.parametrize(("hint", "attempts", "collected"), [("1", 3, 1), ("3600", 1, 0)])
async def test_retry_after_is_bounded_and_deferred(
    hint: str, attempts: int, collected: int
) -> None:
    calls = 0

    def serve(req):
        nonlocal calls
        assert_tools_call(req)
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": hint})
        return response({"hits": [HN], "nbPages": 1})

    scout = collector(serve)
    try:
        report = await scout.collect(request("hackernews"))
        assert report.attempts == attempts and len(report.records) == collected
        if collected == 0:
            next_run = await scout.collect(request("hackernews", run_id="run_next"))
            assert next_run.errors == {"hackernews:deferred": 1} and calls == 1
    finally:
        await scout.aclose()


async def test_fifth_consecutive_failure_opens_circuit() -> None:
    serve = Mock(return_value=httpx.Response(502))
    scout = collector(serve)
    try:
        report = await scout.collect(request("hackernews"))
        assert report.attempts == 5 and report.fetched == 0
        closed = await scout.collect(request("hackernews", run_id="run_next"))
        assert closed.errors == {"hackernews:circuit-open": 1}
        assert serve.call_count == 5
    finally:
        await scout.aclose()


@pytest.mark.parametrize("acknowledged", [False, True])
async def test_exact_a4_contract_and_real_501_do_not_claim_ingestion(acknowledged: bool) -> None:
    captured = []
    actual = httpx.ASGITransport(build_kb(KbSettings(fixture=True)))

    async def receive(req):
        assert req.url.host == "kb" and req.url.path == "/ingest"
        assert req.headers["Idempotency-Key"] == "scout:run_a3"
        captured.extend(RawItem.model_validate(row) for row in json.loads(req.content))
        if acknowledged:
            return httpx.Response(
                200, json={"added": 1, "duplicates": 0, "dropped": 0, "card_ids": ["card_fixture"]}
            )
        return await actual.handle_async_request(req)

    def serve(req):
        body = assert_tools_call(req)
        return response({"hits": [HN], "nbPages": 1}, body["url"])

    scout = collector(serve, httpx.MockTransport(receive))
    try:
        report = await scout.collect(request("hackernews", budget=1))
        assert len(captured) == 1 and captured[0].external_id == "12"
        assert captured[0].payload["provenance"]["requested_url"].startswith("https://hn.algolia")
        assert report.response().ingested_card_ids == (["card_fixture"] if acknowledged else [])
        assert report.receiver == ("accepted" if acknowledged else "unavailable")
        if not acknowledged:
            assert report.receiver_status == 501
    finally:
        await scout.aclose()


async def test_ask_hn_is_planned_and_a_post_without_a_link_is_kept() -> None:
    scout = collector(Mock())
    try:
        for scheduled, first in ((True, "show_hn"), (False, "story")):
            plan = make_plan("hackernews", ["notes"], scout.policy, scheduled=scheduled)
            assert [httpx.URL(p.url).params["tags"] for p in plan[:2]] == [first, "ask_hn"]
            assert plan[0].series != plan[1].series
        provenance = Provenance(STAMP, None, 0)
        ask = normalise(plan[1], HN | {"title": "Ask HN: Notes?", "url": None}, provenance)
        assert ask and ask.url == "https://news.ycombinator.com/item?id=12"
        assert normalise(plan[1], HN | {"url": None}, provenance) is None
    finally:
        await scout.aclose()
