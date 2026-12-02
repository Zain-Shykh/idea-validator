"""The harness registers a user and saves its profile before anything else (Z10-28), and drift
leaves those users out. M2 here is a scripted fake."""

import asyncio
import json
import re
from collections.abc import Callable

import httpx
import pytest

import labelled
import run_eval
from common import context
from common.contracts.profile import UserCredentials
from common.http import ServiceClient
from profile_service.fixture import build_app as profile_fixture
from profile_service.settings import ProfileSettings

Reply = Callable[[httpx.Request], httpx.Response | None]


def refuse(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": "m"}})


class Peers:
    """Records every call. M2 registers and saves; the next step (the idea) is refused, so a test
    sees exactly what happened up to there."""

    def __init__(self, fault: Reply = lambda _: None) -> None:
        self.fault = fault
        self.calls: list[httpx.Request] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        await asyncio.sleep(0)  # lets concurrent runs interleave
        if (reply := self.fault(request)) is not None:
            return reply
        if request.url.path == "/internal/users":
            email = json.loads(request.content)["email"]
            return httpx.Response(200, json={"user_id": f"id-{email}", "email": email})
        if request.method == "PUT":
            return httpx.Response(200, content=request.content)
        return refuse(422, "STOP_HERE")

    def paths(self) -> list[tuple[str, str]]:
        return [(r.method, r.url.path) for r in self.calls]


def harness(peers: Peers, retries: int = 0) -> run_eval.Harness:
    transport = httpx.MockTransport(peers)
    clients = [
        ServiceClient(f"http://{name}", transport=transport, retries=retries)
        for name in ("orchestrator", "profile", "agentops")
    ]
    return run_eval.Harness(*clients, tag="T_1", timeout_s=5, poll_s=0.01)


async def test_register_then_profile_then_idea_all_as_the_new_user() -> None:
    peers = Peers()
    idea = labelled.load_ideas()[0]
    entry = await harness(peers).run(idea)

    user = entry["user_id"]
    assert peers.paths() == [
        ("POST", "/internal/users"),
        ("PUT", f"/internal/profiles/{user}"),
        ("POST", "/internal/ideas"),
    ]
    register, save, store = peers.calls
    assert "x-user-id" not in register.headers
    assert save.headers["x-user-id"] == store.headers["x-user-id"] == user
    assert json.loads(save.content) == idea.student(user).model_dump(mode="json")
    assert json.loads(store.content)["user_id"] == user
    assert entry["error"] == "STOP_HERE (HTTP 422)"
    assert context.user_id_var.get() is None


async def test_every_labelled_idea_gets_valid_credentials_and_keeps_no_password() -> None:
    peers = Peers()
    it = harness(peers)
    entries = [await it.run(i) for i in labelled.load_ideas()]

    sent = [json.loads(r.content) for r in peers.calls if r.url.path == "/internal/users"]
    for body in sent:
        UserCredentials.model_validate(body)
        email = body["email"]
        # what M2 accepts (services.py register)
        assert len(email) <= 254 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        assert email == email.lower() and email.endswith("@eval.invalid")
        assert len(email.split("@")[0]) <= 64
    assert len({b["email"] for b in sent}) == len(sent) == len(entries)
    assert len({b["password"] for b in sent}) == len(sent)
    assert not any(b["password"] in json.dumps(entries) for b in sent)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (refuse(409, "CONFLICT"), "CONFLICT (HTTP 409)"),
        (refuse(503, "STORE_UNAVAILABLE"), "STORE_UNAVAILABLE (HTTP 503)"),
        (httpx.Response(200, json={"user_id": "", "email": "a@b.c"}), "INVALID_RESPONSE"),
    ],
)
async def test_a_failed_registration_is_sent_once_and_nothing_follows(
    response: httpx.Response, error: str
) -> None:
    peers = Peers(lambda r: response if r.url.path == "/internal/users" else None)
    entry = await harness(peers, retries=2).run(labelled.load_ideas()[0])

    assert error in entry["error"] and "user_id" not in entry and entry["run_id"] is None
    assert peers.paths() == [("POST", "/internal/users")]


async def test_a_failed_profile_save_starts_no_run() -> None:
    peers = Peers(lambda r: refuse(422, "BAD_PROFILE") if r.method == "PUT" else None)
    entry = await harness(peers).run(labelled.load_ideas()[0])

    assert entry["error"] == "BAD_PROFILE (HTTP 422)" and entry["run_id"] is None
    # the account is left without a profile; it has no run, so drift has nothing to leave out
    assert "user_id" not in entry
    assert [m for m, _ in peers.paths()] == ["POST", "PUT"]
    assert context.user_id_var.get() is None


async def test_concurrent_runs_never_send_another_runs_user() -> None:
    """load_validate runs many at once through one Harness."""
    peers = Peers()
    it = harness(peers)
    entries = await asyncio.gather(*(it.run(i) for i in labelled.load_ideas()[:8]))

    assert len({e["user_id"] for e in entries}) == 8
    for call in peers.calls:
        if call.method == "PUT":
            assert call.headers["x-user-id"] == call.url.path.rsplit("/", 1)[1]
        elif call.url.path == "/internal/ideas":
            assert call.headers["x-user-id"] == json.loads(call.content)["user_id"]


async def test_the_a1_profile_fixture_cannot_serve_the_harness() -> None:
    """``k8s/overlays/dev`` selects this fixture (PROFILE_DEMO_MODE=true): evaluation and load
    need an overlay with the real Profile (a7 and later)."""
    app = profile_fixture(ProfileSettings(demo_mode=True))
    client = ServiceClient("http://profile", transport=httpx.ASGITransport(app), retries=0)
    it = run_eval.Harness(client, client, client, tag="t")
    entry = await it.run(labelled.load_ideas()[0])
    assert entry["error"] == "A1_STUB (HTTP 501)" and "user_id" not in entry
