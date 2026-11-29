"""M1's opt-in A1 Validate demo. Production authentication is an A8 concern."""

import hmac
import re
import secrets
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import FastAPI, Path, Request, Response
from pydantic import Field
from pydantic_settings import SettingsConfigDict

from common import context
from common.contracts.core import HealthStatus, RunStatus, StudentProfile, Workflow
from common.contracts.gateway import RunAccepted, ValidateRequest
from common.contracts.orchestrator import ApproveRequest, StartRunRequest, StartRunResponse
from common.contracts.profile import Idea, IdeaCreate
from common.http import ServiceClient, ServiceError
from common.service import ApiError, create_app, error_response
from common.settings import ServiceSettings

COOKIE = "a1_session"
SESSION = re.compile(r"(demo_[a-f0-9]{32})\.([a-f0-9]{64})")
RunId = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class GatewaySettings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="GATEWAY_")
    demo_mode: bool = False
    orchestrator_url: str | None = Field(default=None, validation_alias="ORCHESTRATOR_URL")
    profile_url: str | None = Field(default=None, validation_alias="PROFILE_URL")


@contextmanager
def trusted_user(user: str | None) -> Iterator[None]:
    token = context.user_id_var.set(user)
    try:
        yield
    finally:
        context.user_id_var.reset(token)


def client(url: str | None, transport: httpx.AsyncBaseTransport | None) -> ServiceClient | None:
    try:
        parsed = httpx.URL(url or "")
    except httpx.InvalidURL:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.host:
        return None
    return ServiceClient(str(parsed), timeout=httpx.Timeout(5), transport=transport)


def build_app(
    settings: GatewaySettings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings or GatewaySettings()
    orchestrator = client(settings.orchestrator_url, transport)
    profiles = client(settings.profile_url, transport)
    session_key = secrets.token_bytes(32)

    def signature(user: str) -> str:
        return hmac.digest(session_key, user.encode(), "sha256").hex()

    def session(request: Request) -> str | None:
        match = SESSION.fullmatch(request.cookies.get(COOKIE, ""))
        if match is None:
            return None
        user, proof = match.groups()
        return user if hmac.compare_digest(proof, signature(user)) else None

    def peers() -> tuple[ServiceClient, ServiceClient]:
        if not settings.demo_mode:
            raise ApiError(503, "DEMO_DISABLED", "Enable the gateway demo in the dev deployment")
        if orchestrator is None or profiles is None:
            raise ApiError(503, "NOT_READY", "Configure the Profile and Orchestrator URLs")
        return orchestrator, profiles

    def require_session(request: Request) -> str:
        user = session(request)
        if user is None:
            raise ApiError(404, "NOT_FOUND", "Unknown run")
        return user

    async def ready() -> bool:
        m3, m2 = peers()
        with trusted_user(None):
            for peer in (m2, m3):
                try:
                    reply = await peer.request(
                        "GET", "/ready", response_model=HealthStatus, retry=False,
                        timeout=httpx.Timeout(1),
                    )  # fmt: skip
                except ServiceError:
                    return False
                if reply.status != "ready":
                    return False
        return True

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            for peer in (orchestrator, profiles):
                if peer is not None:
                    await peer.aclose()

    app = create_app("gateway", ready_check=ready, settings=settings, lifespan=lifespan)

    @app.get("/api/health")
    async def public_health() -> HealthStatus:
        return HealthStatus(status="ok")

    @app.get("/api/ready", response_model=HealthStatus)
    async def public_ready() -> HealthStatus:
        if not await ready():
            raise ApiError(503, "NOT_READY", "Gateway dependencies are unready")
        return HealthStatus(status="ready")

    @app.exception_handler(ServiceError)
    async def downstream_error(_: Request, exc: ServiceError) -> Response:
        if exc.status == 404:
            return error_response(404, "NOT_FOUND", "Unknown run or idea")
        if exc.status == 409:
            return error_response(409, "CONFLICT", "The run has no matching pending action")
        if exc.status is None or exc.status == 503:
            return error_response(503, "DEPENDENCY_UNAVAILABLE", "A workflow peer is unavailable")
        return error_response(
            502, "DOWNSTREAM_ERROR", "A workflow peer returned an unexpected reply"
        )

    @app.post("/api/validate", status_code=202)
    async def validate(body: ValidateRequest, request: Request, response: Response) -> RunAccepted:
        m3, m2 = peers()
        if body.idea_id is not None:
            raise ApiError(501, "A1_STUB", "A1 creates a new idea for each Validate request")
        user = session(request)
        if user is None:
            user = f"demo_{uuid4().hex}"
            response.set_cookie(
                COOKIE, f"{user}.{signature(user)}", httponly=True,
                secure=request.url.scheme == "https", samesite="strict", max_age=3600,
            )  # fmt: skip
        with trusted_user(user):
            profile = await m2.request(
                "GET", f"/internal/profiles/{user}", response_model=StudentProfile, retry=False
            )
            new_idea = IdeaCreate(
                user_id=user, title=body.idea.title, text=body.idea.text, source="own"
            )
            idea = await m2.request(
                "POST", "/internal/ideas", body=new_idea, response_model=Idea, retry=False
            )
            if profile.user_id != user or idea.user_id != user or len(idea.versions) != 1:
                raise ApiError(502, "DOWNSTREAM_ERROR", "Profile returned an invalid demo fixture")
            version = idea.versions[0]
            run = await m3.request(
                "POST", "/runs",
                body=StartRunRequest(
                    workflow=Workflow.VALIDATE, user_id=user, profile=profile,
                    idea_version_id=version.id,
                ),
                response_model=StartRunResponse, retry=False,
            )  # fmt: skip
        return RunAccepted(run_id=run.run_id, idea_id=idea.id, version=version.version)

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: RunId, request: Request) -> RunStatus:
        m3, _ = peers()
        with trusted_user(require_session(request)):
            return await m3.request("GET", f"/runs/{run_id}", response_model=RunStatus, retry=False)

    @app.post("/api/runs/{run_id}/approve", status_code=202, response_class=Response)
    async def approve(run_id: RunId, body: ApproveRequest, request: Request) -> Response:
        m3, _ = peers()
        with trusted_user(require_session(request)):
            await m3.request("POST", f"/runs/{run_id}/approve", body=body, retry=False)
        return Response(status_code=202)

    return app


app = build_app()
