"""M2 development fixture for the live Validate path."""

from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Response
from pydantic_settings import SettingsConfigDict

from common.contracts.core import Compute, Goal, RunState, StudentProfile, Verdict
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
from common.service import ApiError, create_app
from common.settings import ServiceSettings


class ProfileSettings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="PROFILE_")
    demo_mode: bool = False


def missing() -> ApiError:
    return ApiError(404, "NOT_FOUND", "Unknown A1 fixture record")


def planned() -> ApiError:
    return ApiError(501, "A1_STUB", "This Profile operation starts in a later phase")


def build_app(settings: ProfileSettings | None = None) -> FastAPI:
    settings = settings or ProfileSettings()

    async def require_demo() -> None:
        if not settings.demo_mode:
            raise ApiError(503, "DEMO_DISABLED", "Enable the Profile fixture in the dev deployment")

    app = create_app("profile", lambda: settings.demo_mode, settings=settings)
    dev = [Depends(require_demo)]

    ideas: dict[str, Idea] = {}
    runs: dict[str, RunRecord] = {}
    approvals: dict[str, Approval] = {}
    verdicts: dict[tuple[str, int], VerdictStore] = {}

    @app.get("/internal/profiles/{user_id}", dependencies=dev)
    async def profile(user_id: str) -> StudentProfile:
        return StudentProfile(
            user_id=user_id,
            skills=["Python"],
            hours_per_week=5,
            weeks_available=4,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
            interests=[],
        )

    @app.post("/internal/ideas", status_code=201, dependencies=dev)
    async def create_idea(
        body: IdeaCreate,
        key: Annotated[str | None, Header(alias=IDEMPOTENCY_HEADER)] = None,
    ) -> Idea:
        # Retries from a trusted internal client share the key. Different users never share an id.
        suffix = uuid4().hex if key is None else suffix_for_key(body.user_id, key)
        idea_id = f"idea_{suffix}"
        if idea_id not in ideas:
            now = datetime.now(UTC)
            ideas[idea_id] = Idea(
                id=idea_id,
                user_id=body.user_id,
                title=body.title,
                source=body.source,
                niche_id=body.niche_id,
                created_at=now,
                versions=[
                    IdeaVersion(
                        id=f"version_{suffix}",
                        idea_id=idea_id,
                        version=1,
                        created_at=now,
                        text=body.text,
                        origin="initial",
                    )
                ],
            )
        return ideas[idea_id]

    @app.get("/internal/ideas/versions/{version_id}", dependencies=dev)
    async def idea_of_version(version_id: str) -> Idea:
        idea = ideas.get(version_id.replace("version_", "idea_", 1))
        if idea is None or idea.versions[0].id != version_id:
            raise missing()
        return idea

    @app.get("/internal/ideas/{idea_id}", dependencies=dev)
    async def get_idea(idea_id: str) -> Idea:
        if idea_id not in ideas:
            raise missing()
        return ideas[idea_id]

    @app.get("/internal/ideas/{idea_id}/versions/{version}/verdict", dependencies=dev)
    async def get_verdict(idea_id: str, version: int) -> VerdictStore:
        if (idea_id, version) not in verdicts:
            raise missing()
        return verdicts[idea_id, version]

    @app.post("/internal/runs", status_code=201, dependencies=dev)
    async def create_run(body: RunCreate) -> RunRecord:
        return runs.setdefault(
            body.run_id,
            RunRecord(**body.model_dump(), status=RunState.QUEUED, created_at=datetime.now(UTC)),
        )

    @app.get("/internal/runs/{run_id}", dependencies=dev)
    async def get_run(run_id: str) -> RunRecord:
        if run_id not in runs:
            raise missing()
        return runs[run_id]

    @app.patch("/internal/runs/{run_id}", dependencies=dev)
    async def update_run(run_id: str, body: RunUpdate) -> RunRecord:
        previous = await get_run(run_id)
        updates = body.model_dump(exclude_none=True, exclude_unset=True)
        if "result" in body.model_fields_set:
            updates["result"] = body.result
        runs[run_id] = RunRecord.model_validate({**previous.model_dump(), **updates})
        return runs[run_id]

    @app.post("/internal/verdicts", status_code=201, dependencies=dev)
    async def store_verdict(body: VerdictStore) -> VerdictStored:
        idea = await idea_of_version(body.idea_version_id)
        if (body.verdict.idea_id, body.verdict.version) != (idea.id, idea.versions[0].version):
            raise ApiError(422, "INVALID_VERSION", "Verdict does not match the idea version")
        verdicts[idea.id, body.verdict.version] = body
        return VerdictStored(verdict_id=f"verdict_{body.verdict.run_id}")

    @app.post("/internal/approvals", status_code=201, dependencies=dev)
    async def create_approval(body: ApprovalCreate) -> Approval:
        await get_run(body.run_id)
        return approvals.setdefault(
            body.request.approval_id, Approval(**body.model_dump(), decision="pending")
        )

    @app.patch("/internal/approvals/{approval_id}", dependencies=dev)
    async def decide_approval(approval_id: str, body: ApprovalUpdate) -> Approval:
        if approval_id not in approvals:
            raise missing()
        approval = approvals[approval_id]
        if approval.decision != "pending":
            if approval.decision != body.decision:
                raise ApiError(409, "ALREADY_DECIDED", "Approval already has a decision")
            return approval
        approvals[approval_id] = approval.model_copy(
            update={"decision": body.decision, "decided_at": datetime.now(UTC)}
        )
        return approvals[approval_id]

    @app.get("/internal/cache/verdicts/{key}", dependencies=dev)
    async def cached_verdict(key: str) -> CachedVerdict:
        return CachedVerdict(hit=False)

    @app.put("/internal/cache/verdicts/{key}", status_code=204, dependencies=dev)
    async def cache_verdict(key: str, _body: Verdict) -> Response:
        return Response(status_code=204)

    @app.post("/internal/users", dependencies=dev)
    @app.post("/internal/users/verify", dependencies=dev)
    async def users(_body: UserCredentials) -> User:
        raise planned()

    @app.put("/internal/profiles/{user_id}", dependencies=dev)
    async def update_profile(user_id: str, _body: StudentProfile) -> StudentProfile:
        raise planned()

    @app.post("/internal/ideas/{idea_id}/versions", dependencies=dev)
    async def add_version(idea_id: str, _body: IdeaVersionCreate) -> IdeaVersion:
        raise planned()

    @app.get("/internal/compare", dependencies=dev)
    async def compare(a: str, b: str) -> CompareResponse:
        raise planned()

    return app


def suffix_for_key(user_id: str, key: str) -> str:
    """Namespace retry ids by user without reflecting caller input into a URL."""
    return sha256(f"{len(user_id)}:{user_id}{key}".encode()).hexdigest()[:32]


app = build_app()
