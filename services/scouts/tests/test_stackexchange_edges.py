"""Z13 edge cases: hostile query words, error replies, quota and backoff."""

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import yaml

from common.contracts.scouts import ScoutRequest
from scouts.collect import Collector, Settings
from scouts.connectors import Provenance, ScoutPolicy, make_plan, normalise
from tools.policy import Sources

ROOT = Path(__file__).parents[3]
CONFIG = yaml.safe_load((ROOT / "config/sources.yaml").read_text())
POLICY = ScoutPolicy.model_validate(CONFIG["scouts"])
HOSTILE = "a&site=evil&key=x#frag https://evil.example/?q=1 ../../x %00"
QUESTION = {"item_type": "question", "question_id": 7, "title": "Lost notes", "body": "Help"}


@pytest.mark.parametrize("source", ["stackexchange", "hackernews", "github"])
def test_hostile_query_words_cannot_change_the_destination_or_parameters(source: str) -> None:
    allowed = Sources.model_validate(CONFIG)
    for page in make_plan(source, [HOSTILE], POLICY, complaints_only=True):  # type: ignore[arg-type]
        allowed.check(source, page.url)
        url = httpx.URL(page.url)
        assert not url.fragment and "key" not in url.params
        if source == "stackexchange":
            assert url.params["site"] in POLICY.stackexchange_sites


def test_hostile_sites_fall_back_to_the_default_sites() -> None:
    pages = make_plan("stackexchange", ["x"], POLICY, sites=["evil.example/#", "a&site=b"])
    assert {httpx.URL(p.url).params["site"] for p in pages} == set(POLICY.stackexchange_sites[:3])


@pytest.mark.parametrize("key", ["../1", "1?x=2", -1, True, None])
def test_hostile_question_ids_are_dropped(key: object) -> None:
    page = make_plan("stackexchange", ["x"], POLICY)[0]
    provenance = Provenance(datetime.now(UTC), None, 0)
    assert normalise(page, QUESTION | {"question_id": key}, provenance) is None


def test_punctuation_words_are_not_planned_pages() -> None:
    # the planner drops them (validators); the connector gets word queries only
    pages = make_plan("stackexchange", ["lost notes"], POLICY)
    assert all(httpx.URL(p.url).params["q"] for p in pages)


def fetched(content: object) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "status": 200,
            "content": json.dumps(content),
            "sanitised": True,
            "injection_flags": 0,
            "from_cache": False,
            "fetched_at": datetime.now(UTC).isoformat(),
        },
    )


async def run(serve, *sources: str, budget: int = 8):  # type: ignore[no-untyped-def]
    async def no_sleep(_: float) -> None:
        return

    scout = Collector(
        Settings(tools_url="http://tools"), transport=httpx.MockTransport(serve), sleep=no_sleep
    )
    try:
        return await scout.collect(
            ScoutRequest(
                queries=["lost notes"], sources=list(sources), page_budget=budget, run_id="run_z13"
            )
        )
    finally:
        await scout.aclose()


async def test_rejected_stackexchange_requests_do_not_stop_other_sources() -> None:
    # what M5 returns for the API's HTTP 400 throttle_violation (daily quota used up)
    def serve(req: httpx.Request) -> httpx.Response:
        if json.loads(req.content)["connector"] == "stackexchange":
            return httpx.Response(400)
        return fetched({"hits": [], "nbPages": 1})

    report = await run(serve, "stackexchange", "hackernews", budget=12)
    assert report.fetched >= 1 and 1 <= report.errors["stackexchange:400"] <= 5


async def test_backoff_is_obeyed() -> None:
    calls = 0

    def serve(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return fetched({"items": [QUESTION], "has_more": True, "backoff": 30})

    await run(serve, "stackexchange")
    assert calls == 1  # the test sleeps for nothing, so any further call ignored the backoff


async def test_an_absurd_backoff_does_not_break_collection() -> None:
    def serve(_: httpx.Request) -> httpx.Response:
        return fetched({"items": [QUESTION], "has_more": True, "backoff": 10**400})

    report = await run(serve, "stackexchange")
    assert report.fetched == 1 and report.records
