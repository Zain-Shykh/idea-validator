"""Gateway route contracts and rate limiter failure."""

import json
import secrets
from uuid import uuid4

import httpx
from pydantic import SecretStr
from redis.exceptions import ConnectionError as RedisConnectionError

from gateway.main import GatewaySettings, build_app
from gateway.session import Sessions


async def test_run_actions_only_forward_authenticated_identity() -> None:
    class RateStore:
        async def eval(self, *_args):
            return [1, 60]

    seen = []
    owner = str(uuid4())
    key = secrets.token_urlsafe(32)

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "orchestrator"
        assert request.headers["X-User-Id"] == owner
        assert "Authorization" not in request.headers
        seen.append((request.url.path, json.loads(request.content)))
        return httpx.Response(202)

    app = build_app(
        GatewaySettings(jwt_secret=SecretStr(key), orchestrator_url="http://orchestrator"),
        transport=httpx.MockTransport(respond),
        redis=RateStore(),
    )
    headers = {"Authorization": f"Bearer {Sessions(key, 60).issue(owner)}", "X-User-Id": "forged"}
    answer = {"answers": [{"question_id": "one", "answer": "yes"}]}
    approve = {"approval_id": "one", "decision": "approve"}
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://gateway") as client,
    ):
        for action, body in (("answer", answer), ("approve", approve)):
            path = f"/api/runs/run_example/{action}"
            assert (await client.post(path, json=body)).status_code == 401
            assert (
                await client.post(path, json=body | {"user_id": "forged"}, headers=headers)
            ).status_code == 422
            accepted = await client.post(path, json=body, headers=headers)
            assert accepted.status_code == 202 and accepted.content == b""
    assert seen == [("/runs/run_example/answer", answer), ("/runs/run_example/approve", approve)]


async def test_rate_limiter_outage_fails_closed() -> None:
    config = GatewaySettings(jwt_secret=SecretStr(secrets.token_urlsafe(32)))

    def unreachable(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("Gateway should reject requests when rate limiting is unavailable")

    class OfflineStore:
        async def eval(self, *_args):
            raise RedisConnectionError("test outage")

    app = build_app(config, redis=OfflineStore(), transport=httpx.MockTransport(unreachable))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://gateway") as client,
    ):
        assert (await client.get("/api/health")).status_code == 200
        assert (await client.get("/api/ready")).status_code == 503
        reply = await client.post(
            "/api/auth/login", json={"email": "x@example.invalid", "password": "invalid-pass"}
        )
        assert reply.status_code == 503
        assert reply.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
