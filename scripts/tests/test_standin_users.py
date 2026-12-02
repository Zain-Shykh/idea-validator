"""The stand-in registers users and saves profiles as M2 does, so the harness gets past its
first calls on the cluster (Z10-28, spec Z11 B2 R2)."""

import json
from pathlib import Path

import httpx
import pytest

import labelled
import run_eval
from common.contracts.profile import Idea, User
from common.http import ServiceClient
from standin import build_app

FIXTURES = Path(__file__).resolve().parents[2] / "eval/fixtures"


@pytest.fixture
def client() -> httpx.AsyncClient:
    app = build_app(FIXTURES / "cards_small.jsonl")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://standin")


async def test_every_user_is_new_and_the_password_is_not_echoed(client: httpx.AsyncClient) -> None:
    body = {"email": "a@eval.invalid", "password": "pw-not-to-be-echoed"}
    first, second = [await client.post("/internal/users", json=body) for _ in range(2)]
    assert User.model_validate_json(first.text).user_id != second.json()["user_id"]
    assert body["password"] not in first.text


async def test_bad_credentials_and_profiles_are_refused(client: httpx.AsyncClient) -> None:
    short = {"email": "a@eval.invalid", "password": "short"}
    assert (await client.post("/internal/users", json=short)).status_code == 422
    assert (await client.put("/internal/profiles/u", json={"user_id": "u"})).status_code == 422


async def test_the_real_harness_gets_a_user_a_profile_and_an_idea_from_it() -> None:
    service = ServiceClient(
        "http://profile",
        transport=httpx.ASGITransport(build_app(FIXTURES / "cards_small.jsonl")),
        retries=0,
    )
    sent: list[str] = []
    original = service.post

    async def post(path: str, body: object = None, **kwargs: object) -> object:
        reply = await original(path, body, **kwargs)  # type: ignore[arg-type]
        if isinstance(reply, Idea):
            sent.append(json.dumps(reply.model_dump(mode="json")))
        return reply

    service.post = post  # type: ignore[method-assign]
    nothing = ServiceClient(
        "http://orchestrator",
        transport=httpx.MockTransport(lambda _: httpx.Response(418)),
        retries=0,
    )
    harness = run_eval.Harness(nothing, service, nothing, tag="load_t")
    entry = await harness.run(labelled.load_ideas()[0])

    # M2's part is done; only the (absent) orchestrator fails
    assert entry["error"].endswith("(HTTP 418)")
    assert json.loads(sent[0])["user_id"] == entry["user_id"]
