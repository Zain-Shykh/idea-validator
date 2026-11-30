"""A1 contracts and gateway trust boundary. The network smoke exercises real M3 and M11."""

import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from analyst.main import build_app as build_analyst
from analyst.store import Settings as AnalystSettings
from common import context
from common.contracts.core import RunStatus
from common.contracts.gateway import RunAccepted
from common.contracts.orchestrator import StartRunRequest
from common.contracts.profile import Idea
from gateway.main import COOKIE, GatewaySettings
from gateway.main import build_app as build_gateway
from kb.main import build_app as build_kb
from kb.settings import Settings as KbSettings
from profile_service.main import ProfileSettings
from profile_service.main import build_app as build_profile
from tools.main import app as tools

IDEA = {"idea": {"title": "Room finder", "text": "Find available study rooms."}}
FETCH = {"url": "https://example.invalid", "connector": "test", "run_id": "run_a1"}
CHAT = {
    "run_id": "run_a1",
    "agent": "test",
    "model_alias": "unconfigured-fixture-alias",
    "messages": [{"role": "user", "content": "test"}],
}


class Peers:
    def __init__(self) -> None:
        self.profile = httpx.ASGITransport(build_profile(ProfileSettings(demo_mode=True)))
        self.runs: dict[str, str] = {}
        self.hops: list[tuple[str, str, str | None]] = []
        self.unavailable = False
        self.invalid = False

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        host = request.url.host
        user = request.headers.get(context.USER_ID_HEADER)
        self.hops.append((str(host), path, user))
        if self.unavailable:
            raise httpx.ConnectError("no peer", request=request)
        if host == "profile":
            return await self.profile.handle_async_request(request)
        assert host == "orchestrator"
        if path == "/ready":
            return httpx.Response(200, json={"status": "ready"})
        assert user is not None and user.startswith("demo_")
        if path == "/runs":
            start = StartRunRequest.model_validate_json(request.content)
            assert start.profile.user_id == start.user_id == user
            assert start.idea_version_id and start.idea_version_id.startswith("version_")
            run_id = f"run_{len(self.runs) + 1}"
            self.runs[run_id] = user
            return httpx.Response(202, json={"run_id": run_id})
        parts = path.split("/")
        run_id = parts[2]
        if self.runs.get(run_id) != user:
            return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "private"}})
        if path.endswith("/approve"):
            assert json.loads(request.content) == {"approval_id": "app_a1", "decision": "decline"}
            return httpx.Response(202)
        if self.invalid:
            return httpx.Response(200, json={"run_id": run_id})
        now = datetime.now(UTC).isoformat()
        return httpx.Response(
            200,
            json={
                "run_id": run_id,
                "workflow": "validate",
                "status": "RUNNING",
                "budget": {"max_tokens": 4, "max_cost_usd": 0.01, "max_pages": 2, "max_steps": 10},
                "spend": {},
                "created_at": now,
                "updated_at": now,
            },
        )

    def gateway(self, *, enabled: bool = True) -> FastAPI:
        return build_gateway(
            GatewaySettings(
                demo_mode=enabled,
                orchestrator_url="http://orchestrator:8000",
                profile_url="http://profile:8000",
            ),
            transport=httpx.MockTransport(self),
        )


kb = build_kb(KbSettings(fixture=True))
analyst = build_analyst(AnalystSettings(fixture=True))


@pytest.mark.parametrize("app", [analyst, kb, tools])
def test_passive_services_are_healthy_and_ready(app: FastAPI) -> None:
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").json() == {"status": "ready"}


@pytest.mark.parametrize(
    ("app", "path", "body", "expected"),
    [
        (kb, "/search", {"query": "study rooms"}, {"results": [], "index_version": "a1-empty"}),
        (kb, "/evidence", {"ids": ["card_abc#c1"]}, {"items": [], "missing": ["card_abc#c1"]}),
        (tools, "/fetch", FETCH, None),
        (tools, "/llm/chat", CHAT, None),
    ],
)
def test_typed_post_fixtures(
    app: FastAPI, path: str, body: dict[str, object], expected: dict[str, object] | None
) -> None:
    with TestClient(app) as client:
        rejected = client.post(path, json={})
        assert rejected.status_code == 422
        assert rejected.json()["error"]["code"] == "VALIDATION_ERROR"
        reply = client.post(path, json=body)
    if expected is None:
        assert reply.json()["error"]["code"] in {"DESTINATION_DENIED", "UNSUPPORTED_ALIAS"}
        assert reply.status_code in {403, 422}
    else:
        assert reply.status_code == 200
        assert reply.json() == expected


def test_other_knowledge_and_analyst_routes() -> None:
    with (
        TestClient(kb) as knowledge,
        TestClient(analyst) as trends,
        TestClient(build_profile(ProfileSettings(demo_mode=True))) as profile,
    ):
        assert knowledge.get("/stats").json()["kb_version"] == "a1-empty"
        assert knowledge.get("/cards/card_abc").status_code == 404
        assert knowledge.post("/ingest", json=[]).status_code == 501
        assert trends.get("/niches").json() == {"niches": []}
        assert trends.get("/gaps?niche_id=demo").json() == {"gaps": []}
        assert trends.get("/niches/demo/series").json() == {"niche_id": "demo", "series": []}
        body = {"profile": profile.get("/internal/profiles/demo").json()}
        assert trends.post("/niches/match", json=body).json() == {"niches": []}
        assert trends.post("/niches/match", json={}).status_code == 422


def test_fixture_mode_is_opt_in() -> None:
    peers = Peers()
    with (
        TestClient(peers.gateway(enabled=False)) as gateway,
        TestClient(build_profile()) as profile,
    ):
        assert gateway.get("/api/health").status_code == 200
        assert gateway.get("/ready").status_code == 503
        assert gateway.post("/api/validate", json=IDEA).status_code == 503
        assert profile.get("/health").status_code == 200
        assert profile.get("/ready").status_code == 503
        assert profile.get("/internal/profiles/demo").status_code == 503
        assert peers.hops == []


def test_gateway_uses_signed_session_and_real_profile_contract() -> None:
    peers = Peers()
    with TestClient(peers.gateway()) as client:
        forged = {context.USER_ID_HEADER: "victim"}
        assert client.get("/api/ready", headers=forged).status_code == 200
        assert all(user is None for _, _, user in peers.hops)
        assert client.post("/api/validate", json={"user_id": "victim", **IDEA}).status_code == 422
        reply = client.post("/api/validate", json=IDEA, headers=forged)
        assert reply.status_code == 202 and "HttpOnly" in reply.headers["set-cookie"]
        run = RunAccepted.model_validate_json(reply.content)
        owner_cookie = client.cookies[COOKIE]
        owner = peers.runs[run.run_id]
        assert owner != "victim"
        assert ("orchestrator", "/runs", owner) in peers.hops
        path = f"/api/runs/{run.run_id}"
        assert (
            RunStatus.model_validate_json(client.get(path, headers=forged).content).run_id
            == run.run_id
        )
        assert (
            client.post(
                f"{path}/approve", json={"approval_id": "app_a1", "decision": "decline"}
            ).status_code
            == 202
        )
        client.cookies.clear()
        assert client.get(path, headers={context.USER_ID_HEADER: owner}).status_code == 404
        client.cookies.set(COOKIE, owner_cookie[:-1] + ("0" if owner_cookie[-1] != "0" else "1"))
        assert client.get(path).status_code == 404
        client.cookies.clear()
        second = client.post("/api/validate", json=IDEA, headers=forged)
        assert second.status_code == 202
        assert peers.runs[second.json()["run_id"]] != owner
        assert client.get(path, headers={context.USER_ID_HEADER: owner}).status_code == 404


def test_unready_or_invalid_peer_has_controlled_response() -> None:
    peers = Peers()
    with TestClient(peers.gateway()) as client:
        assert client.get("/api/ready").status_code == 200
        reply = client.post("/api/validate", json=IDEA)
        assert reply.status_code == 202
        path = f"/api/runs/{reply.json()['run_id']}"
        peers.invalid = True
        assert client.get(path).status_code == 502
        peers.unavailable = True
        assert client.get("/api/ready").status_code == 503
        assert client.get("/ready").status_code == 503
        assert client.get(path).status_code == 503


def test_profile_idea_retries_and_version_lookup() -> None:
    with TestClient(build_profile(ProfileSettings(demo_mode=True))) as client:
        assert client.get("/ready").status_code == 200
        url = "/internal/ideas"
        body = {"user_id": "dev", "source": "own", **IDEA["idea"]}
        key = {"Idempotency-Key": "same"}
        first = Idea.model_validate_json(client.post(url, json=body, headers=key).content)
        assert client.post(url, json=body, headers=key).json()["id"] == first.id
        other = client.post(url, json={**body, "user_id": "other"}, headers=key).json()
        assert other["id"] != first.id
        assert (
            client.get(f"/internal/ideas/versions/{first.versions[0].id}").json()["id"] == first.id
        )
        assert client.get(f"/internal/ideas/versions/{first.id}").status_code == 404
        assert client.get("/internal/cache/verdicts/example").json()["hit"] is False
