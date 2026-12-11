"""Gateway public routes and peer lifecycle."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, Header, Path, Query, Request, Response
from fastapi.responses import StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from redis.asyncio import Redis
from redis.exceptions import RedisError

from common.contracts.core import (
    EvidenceItem,
    HealthStatus,
    RunState,
    RunStatus,
    StudentProfile,
    Verdict,
    Workflow,
)
from common.contracts.gateway import (
    DiscoverRequest,
    IdeaVersionWithVerdict,
    IdeaWithVerdict,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    RegisterResponse,
    RunAccepted,
    TokenResponse,
    ValidateRequest,
)
from common.contracts.kb import EvidenceRequest, EvidenceResponse
from common.contracts.ops import OpsSummary
from common.contracts.orchestrator import (
    AnswerRequest,
    ApproveRequest,
    ChallengeRequest,
    ChallengeResponse,
    StartRunRequest,
    StartRunResponse,
    WhatIfApplyResponse,
    WhatIfProposalsResponse,
    WhatIfRunRequest,
)
from common.contracts.profile import (
    CompareResponse,
    Idea,
    IdeaCreate,
    IdeaVersion,
    User,
    VerdictStore,
)
from common.http import IDEMPOTENCY_HEADER, LLM_TIMEOUT, ServiceError
from common.service import ApiError, create_app, error_response
from gateway.events import run_events
from gateway.session import RateLimited, Session, Sessions, limit
from gateway.settings import GatewaySettings, client, trusted_user

ID = r"^[A-Za-z0-9_-]{1,128}$"
RESOURCE_ID = re.compile(ID)
ResourceID = Annotated[str, Path(pattern=ID)]
QueryID = Annotated[str, Query(pattern=ID)]
RetryKey = Annotated[
    str | None, Header(alias=IDEMPOTENCY_HEADER, pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
]
TERMINAL = {RunState.COMPLETED, RunState.FAILED, RunState.CANCELLED, RunState.BUDGET_STOPPED}
CURSOR = r"^(0|[0-9]{1,20}-[0-9]{1,20})$"

PUBLIC_ERRORS = {
    400: ("BAD_REQUEST", "The request could not be accepted"),
    401: ("INVALID_CREDENTIALS", "Invalid credentials"),
    403: ("FORBIDDEN", "The action is forbidden"),
    404: ("NOT_FOUND", "Record not found"),
    409: ("CONFLICT", "The request conflicts with the current state"),
    422: ("INVALID_INPUT", "The request could not be accepted"),
    429: ("RATE_LIMITED", "The peer is rate limited"),
}


def required[T](value: T | None) -> T:
    if value is None:
        raise ApiError(503, "NOT_READY", "Gateway dependencies are unready")
    return value


def build_public_app(
    settings: GatewaySettings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    redis: Redis | None = None,
) -> FastAPI:
    m2 = client(settings.profile_url, transport)
    m3 = client(settings.orchestrator_url, transport)
    ops = client(settings.agentops_url, transport)
    kb = client(settings.kb_url, transport)
    key = settings.jwt_secret.get_secret_value() if settings.jwt_secret else ""
    tokens = Sessions(key, settings.jwt_expire_minutes) if len(key.encode()) >= 32 else None
    owned_redis = redis is None and settings.redis_host is not None
    if owned_redis:
        redis = Redis(
            host=settings.redis_host or "redis",
            port=settings.redis_port,
            password=settings.redis_password.get_secret_value()
            if settings.redis_password
            else None,
            socket_connect_timeout=1,
            socket_timeout=7,
            protocol=2,
        )

    async def ready() -> bool:
        if not all((m2, m3, ops, tokens, redis)):
            return False
        try:
            with trusted_user(None):
                for peer in (required(m2), required(m3), required(ops)):
                    status = await peer.request(
                        "GET", "/ready", response_model=HealthStatus, retry=False,
                        timeout=httpx.Timeout(0.5),
                    )  # fmt: skip
                    if status.status != "ready":
                        return False
            return bool(await required(redis).ping())
        except (RedisError, ServiceError):
            return False

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            for peer in (m2, m3, ops, kb):
                if peer is not None:
                    await peer.aclose()
            if owned_redis and redis is not None:
                await redis.aclose()

    api = create_app("gateway", ready, settings=settings, lifespan=lifespan)

    async def signed_in(request: Request) -> AsyncIterator[Session]:
        session = required(tokens).authenticate(request)
        await limit(required(redis), session.user_id, "requests", 60)
        with trusted_user(session.user_id):
            yield session

    SignedIn = Annotated[Session, Depends(signed_in)]

    async def auth_attempt(request: Request) -> None:
        required(tokens)
        ip = request.client.host if request.client else "unknown"
        await limit(required(redis), ip, "auth", 20)

    async def profile_for(owner: str) -> StudentProfile:
        profile: StudentProfile = await required(m2).request(
            "GET", f"/internal/profiles/{owner}", response_model=StudentProfile
        )
        if profile.user_id != owner:
            raise ServiceError("INVALID_RESPONSE", "Profile owner mismatch")
        return profile

    async def run_status(run_id: str) -> RunStatus:
        result: RunStatus = await required(m3).request(
            "GET", f"/runs/{run_id}", response_model=RunStatus
        )
        if result.run_id != run_id:
            raise ServiceError("INVALID_RESPONSE", "Run identifier mismatch")
        return result

    async def version_verdict(idea_id: str, version: int) -> Verdict | None:
        try:
            stored: VerdictStore = await required(m2).request(
                "GET", f"/internal/ideas/{idea_id}/versions/{version}/verdict",
                response_model=VerdictStore,
            )  # fmt: skip
        except ServiceError as exc:
            if exc.status == 404:
                return None
            raise
        return stored.verdict

    @api.exception_handler(ServiceError)
    async def downstream_error(_: Request, exc: ServiceError) -> Response:
        if exc.status in PUBLIC_ERRORS:
            code, message = PUBLIC_ERRORS[exc.status]
            return error_response(exc.status, code, message)
        if (exc.status is None and exc.code != "INVALID_RESPONSE") or (
            exc.status is not None and exc.status >= 500
        ):
            return error_response(503, "DEPENDENCY_UNAVAILABLE", "A workflow peer is unavailable")
        return error_response(502, "DOWNSTREAM_ERROR", "A workflow peer returned an invalid reply")

    @api.exception_handler(RateLimited)
    async def rate_limited(_: Request, exc: RateLimited) -> Response:
        return error_response(
            429, "RATE_LIMITED", "Too many requests", headers={"Retry-After": str(exc.retry_after)}
        )

    @api.get("/api/health")
    async def public_health() -> HealthStatus:
        return HealthStatus(status="ok")

    @api.get("/api/ready")
    async def public_ready() -> HealthStatus:
        if not await ready():
            raise ApiError(503, "NOT_READY", "Gateway dependencies are unready")
        return HealthStatus(status="ready")

    @api.post("/api/auth/register", status_code=201, dependencies=[Depends(auth_attempt)])
    async def register(body: RegisterRequest) -> RegisterResponse:
        with trusted_user(None):
            user = await required(m2).request(
                "POST", "/internal/users", body=body, response_model=User, retry=False
            )
        return RegisterResponse(user_id=user.user_id)

    @api.post("/api/auth/login", dependencies=[Depends(auth_attempt)])
    async def login(body: LoginRequest, response: Response) -> TokenResponse:
        if len(body.password) < 8 or not body.email.strip():
            raise ApiError(401, "INVALID_CREDENTIALS", "Invalid credentials")
        with trusted_user(None):
            user = await required(m2).request(
                "POST", "/internal/users/verify", body=body, response_model=User, retry=False
            )
        signer = required(tokens)
        try:
            user_id = str(UUID(user.user_id))
        except ValueError:
            raise ServiceError("INVALID_RESPONSE", "Invalid account identifier") from None
        response.headers["Cache-Control"] = "no-store"
        return TokenResponse(
            access_token=signer.issue(user_id), expires_in=int(signer.lifetime.total_seconds())
        )

    @api.get("/api/profile")
    async def read_profile(session: SignedIn) -> StudentProfile:
        return await profile_for(session.user_id)

    @api.put("/api/profile")
    async def save_profile(
        body: ProfileUpdate, session: SignedIn, key: RetryKey = None
    ) -> StudentProfile:
        return await required(m2).request(
            "PUT", f"/internal/profiles/{session.user_id}",
            body=StudentProfile(user_id=session.user_id, **body.model_dump()),
            response_model=StudentProfile, idempotency_key=key, retry=False,
        )  # fmt: skip

    @api.post("/api/discover", status_code=202, response_model_exclude_none=True)
    async def discover(body: DiscoverRequest, session: SignedIn) -> RunAccepted:
        uid = session.user_id
        await limit(required(redis), uid, "starts", 10)
        profile = await profile_for(uid)
        run = await required(m3).request(
            "POST", "/runs",
            body=StartRunRequest(
                workflow=Workflow.DISCOVER, user_id=uid, profile=profile,
                niche_wish=body.niche_wish, max_ideas=body.max_ideas,
            ),
            response_model=StartRunResponse, retry=False,
        )  # fmt: skip
        return RunAccepted(run_id=run.run_id)

    @api.post("/api/validate", status_code=202)
    async def validate(
        body: ValidateRequest, session: SignedIn, key: RetryKey = None
    ) -> RunAccepted:
        uid = session.user_id
        if body.idea_id is not None and not RESOURCE_ID.fullmatch(body.idea_id):
            raise ApiError(422, "INVALID_INPUT", "Invalid idea identifier")
        await limit(required(redis), uid, "starts", 10)
        profile = await profile_for(uid)
        peer = required(m2)
        if body.idea_id is None:
            idea = await peer.request(
                "POST", "/internal/ideas",
                body=IdeaCreate(user_id=uid, source="own", **body.idea.model_dump()),
                response_model=Idea, idempotency_key=key, retry=False,
            )  # fmt: skip
        else:
            idea = await peer.request("GET", f"/internal/ideas/{body.idea_id}", response_model=Idea)
        if idea.user_id != uid or not idea.versions:
            raise ServiceError("INVALID_RESPONSE", "Invalid idea response")
        version = next((v for v in reversed(idea.versions) if v.text == body.idea.text), None)
        if idea.title != body.idea.title or version is None:
            raise ApiError(409, "CONFLICT", "The supplied idea does not match a stored version")
        run = await required(m3).request(
            "POST", "/runs",
            body=StartRunRequest(
                workflow=Workflow.VALIDATE, user_id=uid, profile=profile,
                idea_version_id=version.id,
            ),
            response_model=StartRunResponse, retry=False,
        )  # fmt: skip
        return RunAccepted(run_id=run.run_id, idea_id=idea.id, version=version.version)

    @api.get("/api/runs/{run_id}")
    async def get_run(run_id: ResourceID, _session: SignedIn) -> RunStatus:
        return await run_status(run_id)

    @api.get("/api/runs/{run_id}/events", response_class=StreamingResponse)
    async def events(
        run_id: ResourceID,
        session: SignedIn,
        last_id: Annotated[str, Header(alias="Last-Event-ID", pattern=CURSOR)] = "0",
    ) -> StreamingResponse:
        if any(int(part) >= 2**64 for part in last_id.split("-")):
            raise ApiError(422, "INVALID_INPUT", "Invalid event cursor")
        status = await run_status(run_id)
        store = required(redis)
        try:
            await store.ping()
        except RedisError:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "Event stream unavailable") from None
        return StreamingResponse(
            run_events(
                store,
                run_id,
                last_id,
                terminal=status.status in TERMINAL,
                expires_at=session.expires_at,
            ),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @api.post("/api/runs/{run_id}/answer", status_code=202, response_class=Response)
    async def answer(run_id: ResourceID, body: AnswerRequest, _session: SignedIn) -> Response:
        await required(m3).request("POST", f"/runs/{run_id}/answer", body=body, retry=False)
        return Response(status_code=202)

    @api.post("/api/runs/{run_id}/approve", status_code=202, response_class=Response)
    async def approve(run_id: ResourceID, body: ApproveRequest, _session: SignedIn) -> Response:
        await required(m3).request("POST", f"/runs/{run_id}/approve", body=body, retry=False)
        return Response(status_code=202)

    @api.post("/api/ideas/{idea_id}/challenge")
    async def challenge(
        idea_id: ResourceID, body: ChallengeRequest, _session: SignedIn
    ) -> ChallengeResponse:
        return await required(m3).request(
            "POST", f"/ideas/{idea_id}/challenge", body=body, timeout=LLM_TIMEOUT,
            response_model=ChallengeResponse, retry=False,
        )  # fmt: skip

    @api.post("/api/ideas/{idea_id}/whatif", responses={202: {"model": WhatIfApplyResponse}})
    async def whatif(
        idea_id: ResourceID, body: WhatIfRunRequest, response: Response, session: SignedIn
    ) -> WhatIfProposalsResponse | WhatIfApplyResponse:
        model: type[WhatIfProposalsResponse] | type[WhatIfApplyResponse] = WhatIfProposalsResponse
        if body.apply is not None:
            await limit(required(redis), session.user_id, "starts", 10)
            response.status_code = 202
            model = WhatIfApplyResponse
        return await required(m3).request(
            "POST",
            f"/ideas/{idea_id}/whatif",
            body=body,
            response_model=model,
            retry=False,
            timeout=LLM_TIMEOUT,
        )

    @api.get("/api/ideas")
    async def history(
        session: SignedIn, source: Literal["own", "generated"] | None = None
    ) -> list[IdeaWithVerdict]:
        ideas = await required(m2).request("GET", "/internal/ideas", response_model=list[Idea])
        result = []
        for idea in ideas:
            if idea.user_id != session.user_id or not RESOURCE_ID.fullmatch(idea.id):
                raise ServiceError("INVALID_RESPONSE", "Invalid idea response")
            if source is not None and idea.source != source:
                continue
            latest = None
            for version in reversed(idea.versions):
                latest = await version_verdict(idea.id, version.version)
                if latest is not None:
                    break
            result.append(IdeaWithVerdict(**idea.model_dump(), latest_verdict=latest))
        return result

    @api.get("/api/ideas/{idea_id}/versions")
    async def versions(idea_id: ResourceID, _session: SignedIn) -> list[IdeaVersionWithVerdict]:
        saved = await required(m2).request(
            "GET", f"/internal/ideas/{idea_id}/versions", response_model=list[IdeaVersion]
        )
        return [
            IdeaVersionWithVerdict(
                **version.model_dump(), verdict=await version_verdict(idea_id, version.version)
            )
            for version in saved
        ]

    @api.get("/api/ideas/{idea_id}/versions/{version}/evidence")
    async def cited_evidence(
        idea_id: ResourceID, version: Annotated[int, Path(ge=1)], _session: SignedIn
    ) -> EvidenceResponse:
        card = await version_verdict(idea_id, version)
        if card is None:
            raise ApiError(404, "NOT_FOUND", "Verdict not found")
        if card.idea_id != idea_id or card.version != version:
            raise ServiceError("INVALID_RESPONSE", "Verdict does not match the requested version")
        ids = list(
            dict.fromkeys(citation for score in card.scores for citation in score.evidence_ids)
        )
        if not ids:
            return EvidenceResponse(items=[])
        source = required(kb)
        items: list[EvidenceItem] = []
        for offset in range(0, len(ids), 1000):
            batch = ids[offset : offset + 1000]
            reply: EvidenceResponse = await source.request(
                "POST",
                "/evidence",
                body=EvidenceRequest(ids=batch),
                response_model=EvidenceResponse,
            )
            allowed = set(batch)
            items.extend(item for item in reply.items if item.evidence_id in allowed)
        found = {item.evidence_id for item in items}
        return EvidenceResponse(
            items=items, missing=[identity for identity in ids if identity not in found]
        )

    @api.get("/api/compare")
    async def compare(a: QueryID, b: QueryID, _session: SignedIn) -> CompareResponse:
        return await required(m2).request(
            "GET", "/internal/compare", params={"a": a, "b": b}, response_model=CompareResponse
        )

    @api.get("/api/ops/summary")
    async def ops_summary(_session: SignedIn) -> OpsSummary:
        return await required(ops).request("GET", "/summary", response_model=OpsSummary)

    @api.get("/api/metrics", response_class=Response)
    async def metrics(_session: SignedIn) -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return api
