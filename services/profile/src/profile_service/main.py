"""M2 internal Profile routes and explicit A1 fixture selection."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, Request, Response
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from common.contracts.core import StudentProfile, Verdict
from common.contracts.profile import (
    Approval,
    ApprovalCreate,
    ApprovalUpdate,
    CachedVerdict,
    CompareResponse,
    Idea,
    IdeaCreate,
    IdeaVersion,
    IdeaVersionCreate,
    RunCreate,
    RunRecord,
    RunUpdate,
    User,
    UserCredentials,
    VerdictStore,
    VerdictStored,
)
from common.http import IDEMPOTENCY_HEADER
from common.service import ApiError, create_app, error_response
from profile_service.cache import VerdictCache
from profile_service.fixture import build_app as fixture
from profile_service.repositories import Repository
from profile_service.services import ProfileService
from profile_service.settings import ProfileSettings

__all__ = ["ProfileSettings", "app", "build_app"]
RetryKey = Annotated[str | None, Header(alias=IDEMPOTENCY_HEADER)]


def build_app(settings: ProfileSettings | None = None) -> FastAPI:
    settings = settings or ProfileSettings()
    if settings.demo_mode:
        return fixture(settings)
    database = settings.database()
    repository = Repository(database) if database else None
    service = ProfileService(repository) if repository else None
    cache = VerdictCache(settings)

    def stored() -> ProfileService:
        if service is None:
            raise ApiError(503, "STORE_UNAVAILABLE", "Profile database unavailable")
        return service

    def ready() -> bool:
        try:
            return repository is not None and repository.ready() and cache.ready()
        except (SQLAlchemyError, RedisError):
            return False

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if repository is not None:
                await run_in_threadpool(repository.engine.dispose)
            if cache.client is not None:
                await run_in_threadpool(cache.client.close)

    api = create_app("profile", ready, settings=settings, lifespan=lifespan)

    @api.exception_handler(SQLAlchemyError)
    async def storage_error(_request: Request, _error: SQLAlchemyError) -> Response:
        return error_response(503, "STORE_UNAVAILABLE", "Profile database unavailable")

    @api.post("/internal/users")
    def register(body: UserCredentials) -> User:
        return stored().register(body)

    @api.post("/internal/users/verify")
    def verify(body: UserCredentials) -> User:
        return stored().verify(body)

    @api.get("/internal/profiles/{user_id}")
    def profile(user_id: str) -> StudentProfile:
        return stored().profile(user_id)

    @api.put("/internal/profiles/{user_id}")
    def replace_profile(user_id: str, body: StudentProfile, key: RetryKey = None) -> StudentProfile:
        return stored().save_profile(user_id, body, key)

    @api.post("/internal/ideas", status_code=201)
    def create_idea(body: IdeaCreate, key: RetryKey = None) -> Idea:
        return stored().create_idea(body, key)

    @api.get("/internal/ideas/versions/{version_id}")
    def idea_of_version(version_id: str) -> Idea:
        return stored().idea_of_version(version_id)

    @api.get("/internal/ideas/{idea_id}")
    def idea(idea_id: str) -> Idea:
        return stored().idea(idea_id)

    @api.get("/internal/ideas/{idea_id}/versions")
    def versions(idea_id: str) -> list[IdeaVersion]:
        return stored().idea(idea_id).versions

    @api.post("/internal/ideas/{idea_id}/versions")
    def add_version(idea_id: str, body: IdeaVersionCreate, key: RetryKey = None) -> IdeaVersion:
        return stored().add_version(idea_id, body, key)

    @api.get("/internal/ideas/{idea_id}/versions/{version}/verdict")
    def verdict(idea_id: str, version: int) -> VerdictStore:
        return stored().verdict(idea_id, version)

    @api.get("/internal/ideas/{idea_id}/conversations/{run_id}")
    def conversation(idea_id: str, run_id: str) -> list[dict]:
        return stored().conversation(idea_id, run_id)

    @api.get("/internal/history")
    @api.get("/internal/ideas")
    def history() -> list[Idea]:
        return stored().history()

    @api.get("/internal/compare")
    def compare(a: str, b: str) -> CompareResponse:
        return stored().compare(a, b)

    @api.post("/internal/runs", status_code=201)
    def create_run(body: RunCreate) -> RunRecord:
        return stored().create_run(body)

    @api.get("/internal/runs/{run_id}")
    def run(run_id: str) -> RunRecord:
        return stored().run(run_id)

    @api.patch("/internal/runs/{run_id}")
    def update(run_id: str, body: RunUpdate) -> RunRecord:
        return stored().update_run(run_id, body)

    @api.post("/internal/approvals", status_code=201)
    def approval(body: ApprovalCreate) -> Approval:
        return stored().create_approval(body)

    @api.patch("/internal/approvals/{approval_id}")
    def decide(approval_id: str, body: ApprovalUpdate) -> Approval:
        return stored().decide(approval_id, body)

    @api.post("/internal/verdicts", status_code=201)
    def save_verdict(body: VerdictStore, key: RetryKey = None) -> VerdictStored:
        return stored().store_verdict(body, key)

    @api.get("/internal/cache/verdicts/{key}")
    def cache_hit(key: str) -> CachedVerdict:
        return cache.get(key)

    @api.put("/internal/cache/verdicts/{key}", status_code=204)
    def cache_put(key: str, body: Verdict) -> Response:
        cache.put(stored(), key, body)
        return Response(status_code=204)

    return api


app = build_app()
