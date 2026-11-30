"""Public Gateway against real A7, Redis and M3 with deterministic workflow peers."""

import asyncio
import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from time import time
from uuid import uuid4

import httpx
import jwt
import pytest
from orchestrator_factories import IDEA_TEXT, IDEA_TITLE, Orchestrator, Stack
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy.engine import make_url

from common.contracts.core import RunEvent, RunEventType, Spend
from common.contracts.gateway import RunAccepted, TokenResponse
from common.contracts.ops import OpsSummary
from gateway.events import run_events
from gateway.main import GatewaySettings, build_app
from gateway.session import AUDIENCE, ISSUER
from orchestrator.repositories.events import EventStream
from profile_service.main import ProfileSettings
from profile_service.main import build_app as build_profile
from profile_service.migrate import upgrade

pytestmark = pytest.mark.integration

PROFILE = {
    "skills": ["Python", "React"],
    "hours_per_week": 10,
    "weeks_available": 12,
    "team_size": 2,
    "compute": "laptop",
    "goal": "portfolio",
    "interests": ["education"],
}


@pytest.fixture(scope="module")
def store_urls() -> tuple[str, str]:
    db, redis = os.getenv("A8_TEST_DATABASE_URL"), os.getenv("A8_TEST_REDIS_URL")
    if not db or not redis:
        pytest.skip("disposable A8 PostgreSQL and Redis are required")
    name = make_url(db).database
    assert name and name.startswith("a8_") and name.endswith("_test")
    upgrade(db)
    return db, redis


async def account(client: httpx.AsyncClient) -> tuple[str, str, dict[str, str]]:
    credentials = {"email": f"{uuid4().hex}@example.invalid", "password": secrets.token_hex(12)}
    registered = await client.post("/api/auth/register", json=credentials)
    assert registered.status_code == 201, registered.text
    assert (await client.post("/api/auth/register", json=credentials)).status_code == 409
    bad = await client.post("/api/auth/login", json=credentials | {"password": "wrong"})
    assert bad.status_code == 401
    login = await client.post("/api/auth/login", json=credentials)
    assert login.status_code == 200, login.text
    assert login.headers["Cache-Control"] == "no-store"
    token = TokenResponse.model_validate(login.json())
    assert token.expires_in == 3600
    return registered.json()["user_id"], token.access_token, credentials


async def test_a8_gateway_auth_ownership_routes_sse_limits(store_urls: tuple[str, str]) -> None:
    db, redis_url = store_urls
    profile = build_profile(
        ProfileSettings(database_url=SecretStr(db), redis_url=SecretStr(redis_url))
    )
    stack = Stack()
    stack.scores = dict.fromkeys(
        ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"),
        3.0,
    ) | {"feasibility": 4.0, "learning": 4.0}
    m3 = Orchestrator(stack)
    signing_key = secrets.token_urlsafe(32)
    config = GatewaySettings(
        profile_url="http://profile",
        orchestrator_url="http://orchestrator",
        agentops_url="http://agentops",
        kb_url="http://kb",
        jwt_secret=SecretStr(signing_key),
    )
    assert config.profile_url and config.orchestrator_url
    profile_http = httpx.ASGITransport(profile)
    orchestrator_http = httpx.ASGITransport(m3.app)
    summary = OpsSummary(
        generated_at=datetime.now(UTC), runs_total=0, verdicts_total=0, verdict_counts={},
        cost_per_verdict_usd=0, total_cost_usd=0, agent_latency=[], cache_hit_rate=0,
        scorer_fallbacks=0, approvals={}, blocked_injections=0,
    )  # fmt: skip

    evidence_requests: list[list[str]] = []

    async def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "profile":
            return await profile_http.handle_async_request(request)
        if request.url.host == "orchestrator":
            return await orchestrator_http.handle_async_request(request)
        if request.url.host == "kb":
            assert request.url.path == "/evidence"
            ids = json.loads(request.content)["ids"]
            evidence_requests.append(ids)
            actual_column = ids[0]
            item = {
                "evidence_id": actual_column, "card_id": actual_column.split("#")[0],
                "quote": "A deterministic public excerpt", "source": "fixture",
                "url": "https://example.invalid/source", "retrieved_at": "2026-11-30",
            }  # fmt: skip
            unrelated = {**item, "evidence_id": "card_unrelated#c0", "card_id": "card_unrelated"}
            return httpx.Response(200, json={"items": [item, unrelated], "missing": ids[1:]})
        assert request.url.host == "agentops"
        data = (
            {"status": "ready"} if request.url.path == "/ready" else summary.model_dump(mode="json")
        )
        return httpx.Response(200, json=data)

    stack.overrides["profile", "/"] = profile_http.handle_async_request
    async with Redis.from_url(redis_url, protocol=2) as redis:
        m3.runner.deps.events = EventStream(redis)
        gateway = build_app(config, transport=httpx.MockTransport(route), redis=redis)
        ip = str(uuid4())
        async with (
            profile.router.lifespan_context(profile),
            gateway.router.lifespan_context(gateway),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(gateway, client=(ip, 8080)),
                base_url="http://gateway",
            ) as browser,
        ):
            assert (await browser.get("/api/ready")).status_code == 200
            assert (await browser.get("/api/profile")).status_code == 401
            assert (await browser.get("/internal/users")).status_code == 404
            uid, token, credentials = await account(browser)
            stranger, foreign_token, _ = await account(browser)
            owner_headers = {"Authorization": f"Bearer {token}", "X-User-Id": stranger}
            foreign_headers = {"Authorization": f"Bearer {foreign_token}", "X-User-Id": uid}

            now = datetime.now(UTC)
            claims = {"sub": uid, "iat": now - timedelta(hours=2), "iss": ISSUER, "aud": AUDIENCE}
            expired = jwt.encode(claims | {"exp": now - timedelta(hours=1)}, signing_key, "HS256")
            wrong_audience = jwt.encode(
                claims | {"exp": now + timedelta(minutes=1), "aud": "elsewhere"},
                signing_key,
                "HS256",
            )
            for invalid in (expired, wrong_audience, token[:-5] + "aaaaa"):
                denied = await browser.get(
                    "/api/profile", headers={"Authorization": f"Bearer {invalid}"}
                )
                assert denied.status_code == 401

            absent = await browser.get("/api/profile", headers=owner_headers)
            assert absent.status_code == 404
            for headers in (owner_headers, foreign_headers):
                write = await browser.put("/api/profile", json=PROFILE, headers=headers)
                assert write.status_code == 200, write.text
                assert write.json()["user_id"] == (uid if headers is owner_headers else stranger)
            edit = await browser.put(
                "/api/profile",
                json=PROFILE | {"interests": ["education", "accessibility"]},
                headers=owner_headers,
            )
            assert edit.json()["version"] == 2
            assert (await browser.get("/api/profile", headers=owner_headers)).json() == edit.json()
            spoof = await browser.put(
                "/api/profile", json=PROFILE | {"user_id": stranger}, headers=owner_headers
            )
            assert spoof.status_code == 422

            start = await browser.post(
                "/api/validate",
                json={"idea": {"title": IDEA_TITLE, "text": IDEA_TEXT}},
                headers=owner_headers,
            )
            assert start.status_code == 202, start.text
            accepted = RunAccepted.model_validate(start.json())
            await m3.wait(accepted.run_id)
            run = f"/api/runs/{accepted.run_id}"
            status = await browser.get(run, headers=owner_headers)
            assert status.json()["status"] == "COMPLETED", status.text
            assert (await browser.get(run, headers=foreign_headers)).status_code == 404
            assert (await browser.get(f"{run}/events", headers=foreign_headers)).status_code == 404
            stream = await browser.get(f"{run}/events", headers=owner_headers)
            assert stream.status_code == 200
            assert stream.headers["X-Accel-Buffering"] == "no"
            assert stream.headers["Content-Type"].startswith("text/event-stream")
            frames = [
                frame.splitlines() for frame in stream.text.split("\n\n") if frame.startswith("id:")
            ]
            events = [
                RunEvent.model_validate_json(frame[2].removeprefix("data: ")) for frame in frames
            ]
            assert events[0].type is RunEventType.RUN_STARTED
            assert events[-1].type is RunEventType.RUN_FINISHED
            cursor = frames[-2][0].removeprefix("id: ")
            replay = await browser.get(
                f"{run}/events", headers=owner_headers | {"Last-Event-ID": cursor}
            )
            assert replay.text.count("data: ") == 1
            assert "event: run_finished" in replay.text
            malformed = await browser.get(
                f"{run}/events", headers=owner_headers | {"Last-Event-ID": "$"}
            )
            assert malformed.status_code == 422

            ideas = await browser.get("/api/ideas", params={"source": "own"}, headers=owner_headers)
            assert ideas.json()[0]["latest_verdict"]["run_id"] == accepted.run_id
            versions = await browser.get(
                f"/api/ideas/{accepted.idea_id}/versions", headers=owner_headers
            )
            assert versions.json()[0]["verdict"]["version"] == 1
            citations = f"/api/ideas/{accepted.idea_id}/versions/1/evidence"
            entitled = await browser.get(citations, headers=owner_headers)
            assert entitled.status_code == 200, entitled.text
            data = entitled.json()
            assert len(data["items"]) == 1
            assert data["items"][0]["url"] == "https://example.invalid/source"
            assert set(evidence_requests[0]) == {
                identity
                for score in versions.json()[0]["verdict"]["scores"]
                for identity in score["evidence_ids"]
            }
            assert (await browser.get(citations, headers=foreign_headers)).status_code == 404
            assert len(evidence_requests) == 1

            compare = await browser.get(
                "/api/compare", params={"a": accepted.idea_id, "b": accepted.idea_id},
                headers=owner_headers,
            )  # fmt: skip
            assert len(compare.json()["a"]["scores"]) == 6
            assert (await browser.get("/api/ideas", headers=foreign_headers)).json() == []
            assert (await browser.get("/api/metrics", headers=owner_headers)).status_code == 200
            assert (await browser.get("/api/ops/summary", headers=owner_headers)).json()[
                "runs_total"
            ] == 0

            for action, body in (
                ("answer", {"answers": [{"question_id": "none", "answer": "irrelevant"}]}),
                ("approve", {"approval_id": "none", "decision": "decline"}),
            ):
                assert (
                    await browser.post(f"{run}/{action}", json=body, headers=owner_headers)
                ).status_code == 409
            idea = f"/api/ideas/{accepted.idea_id}"
            whatif = await browser.post(
                f"{idea}/whatif", json={"version": 1}, headers=owner_headers
            )
            assert whatif.status_code == 200, whatif.text
            challenge = await browser.post(
                f"{idea}/challenge",
                json={"version": 1, "claim_id": "unknown"},
                headers=owner_headers,
            )
            assert challenge.status_code == 404
            defended = await browser.post(
                f"{idea}/challenge",
                json={"version": 1, "claim_id": "claim_demand_pain"},
                headers=owner_headers,
            )
            assert defended.status_code == 200, defended.text
            assert defended.json()["outcome"] == "defended"

            applied = await browser.post(
                f"{idea}/whatif",
                json={"version": 1, "apply": whatif.json()["proposals"][0]["proposal_id"]},
                headers=owner_headers,
            )
            assert applied.status_code == 202, applied.text
            assert applied.json()["new_version"] == 2
            await m3.wait(applied.json()["run_id"])

            discover = await browser.post(
                "/api/discover", json={"max_ideas": 1}, headers=owner_headers
            )
            assert discover.status_code == 202, discover.text
            await m3.wait(discover.json()["run_id"])
            assert (
                await browser.get(f"/api/runs/{discover.json()['run_id']}", headers=owner_headers)
            ).json()["status"] == "COMPLETED"

            for _ in range(13):  # eight auth attempts above, two accounts plus retries.
                limited = await browser.post("/api/auth/login", json=credentials)
            assert limited.status_code == 429
            assert 1 <= int(limited.headers["Retry-After"]) <= 60

            # The independent run-start limit is enforced before Profile or M3 is called.
            for _ in range(8):  # three starts above.
                limited = await browser.post(
                    "/api/validate",
                    json={"idea_id": "missing", "idea": {"title": "x", "text": "x"}},
                    headers=owner_headers,
                )
            assert limited.status_code == 429
            for _ in range(61):
                limited = await browser.get("/api/profile", headers=foreign_headers)
            assert limited.status_code == 429
            assert limited.json()["error"]["code"] == "RATE_LIMITED"
    await m3.client.aclose()


async def test_follow_live_redis_events_until_terminal(store_urls: tuple[str, str]) -> None:
    _, redis_url = store_urls
    run_id = f"run_{uuid4().hex}"
    event = RunEvent(
        run_id=run_id, seq=0, ts=datetime.now(UTC), type=RunEventType.RUN_FINISHED,
        message="Finished", spend=Spend(),
    )  # fmt: skip
    async with Redis.from_url(redis_url, protocol=2) as redis:
        stream = run_events(redis, run_id, "0", terminal=False, expires_at=int(time()) + 30)
        assert await anext(stream) == ": connected\n\n"
        pending = asyncio.create_task(anext(stream))
        async with asyncio.timeout(5):
            await asyncio.sleep(0.1)
            assert not pending.done()
            await EventStream(redis).append(event)
            assert "event: run_finished" in await pending
            with pytest.raises(StopAsyncIteration):
                await anext(stream)
