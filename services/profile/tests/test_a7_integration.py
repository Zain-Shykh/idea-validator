"""Isolated real PostgreSQL/Redis evidence through the actual M3 HTTP peer."""

import asyncio
import os
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import pytest
from orchestrator_factories import IDEA_TEXT, IDEA_TITLE, Orchestrator, Stack
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from verdict_factories import make_request

from agentops.migrate import upgrade as upgrade_ops
from common.cache_keys import verdict_key
from common.context import user_id_var
from common.contracts.core import (
    ApprovalRequest,
    Budget,
    ClarifyQuestion,
    IdeaInput,
    PendingInput,
    RunEventType,
    RunState,
    StudentProfile,
    Verdict,
    Workflow,
)
from common.contracts.profile import (
    ApprovalCreate,
    ApprovalUpdate,
    CompareResponse,
    Idea,
    IdeaCreate,
    IdeaVersionCreate,
    RunCreate,
    RunUpdate,
    User,
    VerdictStore,
)
from common.http import ServiceError
from kb.migrate import upgrade as upgrade_kb
from orchestrator.repositories.profile import ProfileStore
from orchestrator.services.downstream import Peers
from orchestrator.services.state_machine import Checkpoint
from orchestrator.settings import OrchestratorSettings
from profile_service.main import ProfileSettings, build_app
from profile_service.migrate import upgrade
from verdict.main import build_app as build_verdict

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def settings() -> ProfileSettings:
    db = os.getenv("A7_TEST_DATABASE_URL")
    redis = os.getenv("A7_TEST_REDIS_URL")
    if not db or not redis:
        pytest.skip("isolated A7 PostgreSQL and Redis are required")
    url = make_url(db)
    assert url.database and url.database.endswith("_test")
    admin = create_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT", hide_parameters=True
    )
    with admin.connect() as conn:
        if not conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :db"), {"db": url.database}
        ):
            quoted = conn.dialect.identifier_preparer.quote(url.database)
            conn.execute(text(f"CREATE DATABASE {quoted}"))
    admin.dispose()
    upgrade_kb(url)
    upgrade_ops(url)
    engine = create_engine(url, hide_parameters=True)
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS a7_test_sentinel"))
        conn.execute(
            text("CREATE TABLE IF NOT EXISTS a7_test_sentinel.probe (id integer PRIMARY KEY)")
        )
        conn.execute(text("INSERT INTO a7_test_sentinel.probe VALUES (7) ON CONFLICT DO NOTHING"))
    upgrade(url)
    upgrade(url)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT id FROM a7_test_sentinel.probe")) == 7
        assert conn.scalar(text("SELECT version_num FROM kb.alembic_version")) == "kb_0002"
        assert conn.scalar(text("SELECT version_num FROM public.alembic_version")) == "0002"
    engine.dispose()
    return ProfileSettings(database_url=SecretStr(db), redis_url=SecretStr(redis))


@contextmanager
def owned_by(user_id: str):
    token = user_id_var.set(user_id)
    try:
        yield
    finally:
        user_id_var.reset(token)


@asynccontextmanager
async def client_for(
    settings: ProfileSettings,
) -> AsyncIterator[tuple[ProfileStore, httpx.AsyncClient]]:
    endpoint = os.getenv("A7_TEST_PROFILE_URL")
    if (
        endpoint
        and settings.redis_url == SecretStr(os.environ["A7_TEST_REDIS_URL"])
        and settings.database_url == SecretStr(os.environ["A7_TEST_DATABASE_URL"])
    ):
        peers = Peers(OrchestratorSettings(profile_url=endpoint))
        try:
            async with httpx.AsyncClient(base_url=endpoint) as client:
                yield ProfileStore(peers), client
        finally:
            await peers.aclose()
        return
    app = build_app(settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        peers = Peers(OrchestratorSettings(profile_url="http://profile"), transport)
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://profile") as client:
                yield ProfileStore(peers), client
        finally:
            await peers.aclose()


async def restart_profile() -> None:
    endpoint = os.getenv("A7_TEST_PROFILE_URL")
    if not endpoint:
        return  # client_for recreates the ASGI app on the next entry
    container = os.environ["A7_TEST_PROFILE_CONTAINER"]
    assert container.startswith("idea-validator-a7-")
    assert urlsplit(endpoint).hostname in {"127.0.0.1", "localhost"}
    await asyncio.to_thread(
        subprocess.run, ["docker", "restart", container], check=True, capture_output=True
    )
    async with httpx.AsyncClient(base_url=endpoint, timeout=2) as http:
        async with asyncio.timeout(20):
            while True:
                try:
                    if (await http.get("/ready")).status_code == 200:
                        return
                except httpx.TransportError:
                    pass
                await asyncio.sleep(0.2)


async def register(client: httpx.AsyncClient) -> User:
    email = f"{uuid4().hex}@example.invalid"
    password = uuid4().hex
    body = {"email": email, "password": password}
    created = await client.post("/internal/users", json=body)
    created.raise_for_status()
    verified = await client.post("/internal/users/verify", json=body)
    verified.raise_for_status()
    assert User.model_validate(verified.json()) == User.model_validate(created.json())
    rejected = await client.post("/internal/users/verify", json={**body, "password": uuid4().hex})
    assert rejected.status_code == 401
    return User.model_validate(created.json())


async def create_profile(client: httpx.AsyncClient, user: User) -> StudentProfile:
    payload = make_request().profile.model_copy(update={"user_id": user.user_id})
    response = await client.put(
        f"/internal/profiles/{user.user_id}",
        json=payload.model_dump(mode="json"),
        headers={"X-User-Id": user.user_id, "Idempotency-Key": "create-profile"},
    )
    response.raise_for_status()
    return StudentProfile.model_validate(response.json())


async def verdict_for(idea: Idea, run_id: str, profile: StudentProfile) -> Verdict:
    request = make_request().model_copy(
        update={
            "idea_id": idea.id,
            "run_id": run_id,
            "profile": profile,
            "version": idea.versions[0].version,
        }
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(build_verdict()),
        base_url="http://verdict",
    ) as client:
        response = await client.post("/verdict", json=request.model_dump(mode="json"))
        response.raise_for_status()
        return Verdict.model_validate(response.json())


def key_for(idea: Idea, profile_version: int, *, rubric: str = "r1") -> str:
    return verdict_key(
        idea_text=f"{idea.title}\n{idea.versions[0].text}",
        user_id=idea.user_id,
        profile_version=profile_version,
        rubric_set=rubric,
        engine_version="e1",
        weights_version="w1",
        kb_version="kb1",
        prompt_versions={"intake": "v1"},
        scorer_model="test",
    )


async def test_real_m3_peer_restart_ownership_and_cache(settings: ProfileSettings) -> None:
    budget = Budget(max_tokens=1000, max_cost_usd=1, max_pages=4, max_steps=20)
    run_id = f"run_{uuid4().hex}"
    approval_id = f"approval_{uuid4().hex}"
    async with client_for(settings) as (store, http):
        owner, stranger = await register(http), await register(http)
        profile = await create_profile(http, owner)
        stranger_profile = await create_profile(http, stranger)
        with owned_by(owner.user_id):
            assert await store.profile(owner.user_id) == profile
            body = IdeaCreate(
                user_id=owner.user_id, title="A7 smoke", text="Initial idea", source="own"
            )
            idea = await store.create_idea(body, "initial")
            assert await store.create_idea(body, "initial") == idea
            assert await store.idea_of_version(idea.versions[0].id) == idea
            run = await store.create_run(
                RunCreate(
                    run_id=run_id,
                    user_id=owner.user_id,
                    workflow=Workflow.VALIDATE,
                    profile_version=profile.version,
                    budget=budget,
                )
            )
            assert run.status == RunState.QUEUED
            now = datetime.now(UTC)
            checkpoint = Checkpoint(
                workflow=Workflow.VALIDATE,
                user_id=owner.user_id,
                status=RunState.RUNNING,
                created_at=run.created_at,
                updated_at=now,
                profile=profile,
                budget=budget,
                idea_id=idea.id,
                idea_version_id=idea.versions[0].id,
                version=1,
                idea=IdeaInput(title=idea.title, text=idea.versions[0].text),
            )
            await store.update_run(
                run_id,
                RunUpdate(status=checkpoint.status, state=checkpoint.model_dump(mode="json")),
            )
            question = ClarifyQuestion(question_id="a7-question", text="Which students?")
            paused = checkpoint.model_copy(
                update={
                    "status": RunState.AWAITING_INPUT,
                    "updated_at": now + timedelta(milliseconds=1),
                    "pending": PendingInput(kind="question", questions=[question]),
                }
            )
            await store.update_run(
                run_id, RunUpdate(status=paused.status, state=paused.model_dump(mode="json"))
            )
            approval = await store.create_approval(
                ApprovalCreate(
                    run_id=run_id,
                    request=ApprovalRequest(
                        approval_id=approval_id,
                        action="deep_search",
                        estimated_cost_usd=0.05,
                        estimated_pages=2,
                    ),
                )
            )
            assert approval.decision == "pending"
        headers = {"X-User-Id": stranger.user_id}
        assert (await http.get(f"/internal/ideas/{idea.id}", headers=headers)).status_code == 404

    await restart_profile()
    async with client_for(settings) as (store, http):
        headers = {"X-User-Id": owner.user_id}
        with owned_by(owner.user_id):
            resumed = await store.get_run(run_id)
            assert Checkpoint.model_validate(resumed.state) == paused
            conversation = f"/internal/ideas/{idea.id}/conversations/{run_id}"
            turns = await http.get(conversation, headers=headers)
            assert turns.json() == [{"kind": "questions", "questions": [question.model_dump()]}]
            foreign_turns = await http.get(conversation, headers={"X-User-Id": stranger.user_id})
            assert foreign_turns.status_code == 404
            resumed_checkpoint = checkpoint.model_copy(
                update={"updated_at": now + timedelta(milliseconds=2)}
            )
            await store.update_run(
                run_id,
                RunUpdate(
                    status=resumed_checkpoint.status,
                    state=resumed_checkpoint.model_dump(mode="json"),
                ),
            )
            waiting = checkpoint.model_copy(
                update={
                    "status": RunState.AWAITING_APPROVAL,
                    "updated_at": now + timedelta(seconds=1),
                    "pending": PendingInput(kind="approval", approval=approval.request),
                }
            )
            await store.update_run(
                run_id,
                RunUpdate(status=waiting.status, state=waiting.model_dump(mode="json")),
            )
            accepted = await store.decide_approval(approval_id, ApprovalUpdate(decision="approved"))
            assert accepted.decision == "approved" and accepted.decided_at
            assert (
                await store.decide_approval(approval_id, ApprovalUpdate(decision="approved"))
                == accepted
            )
            with pytest.raises(ServiceError) as rejected:
                await store.decide_approval(approval_id, ApprovalUpdate(decision="declined"))
            assert rejected.value.status == 409
            newer = checkpoint.model_copy(update={"updated_at": now + timedelta(seconds=2)})
            await store.update_run(
                run_id,
                RunUpdate(status=newer.status, state=newer.model_dump(mode="json")),
            )
            with pytest.raises(ServiceError) as stale:
                await store.update_run(
                    run_id,
                    RunUpdate(status=waiting.status, state=waiting.model_dump(mode="json")),
                )
            assert stale.value.status == 409
            assert Checkpoint.model_validate((await store.get_run(run_id)).state) == newer
            verdict = await verdict_for(idea, run_id, profile)
            payload = VerdictStore(idea_version_id=idea.versions[0].id, verdict=verdict)
            first_verdict = await store.store_verdict(payload, "save-verdict")
            assert await store.store_verdict(payload, "save-verdict") == first_verdict
            assert await store.stored_verdict(idea.id, 1) == payload
            key = key_for(idea, profile.version)
            assert not (await store.cached_verdict(key)).hit
            await store.cache_verdict(key, verdict)
            assert (await store.cached_verdict(key)).verdict == verdict
            assert not (await store.cached_verdict(key_for(idea, profile.version + 1))).hit
            assert not (await store.cached_verdict(key_for(idea, profile.version, rubric="r2"))).hit

        # Protected resources and guessed cache addresses remain isolated.
        with owned_by(stranger.user_id):
            for request in (
                store.idea_of_version(idea.versions[0].id),
                store.get_run(run_id),
                store.update_run(run_id, RunUpdate(status=RunState.FAILED)),
                store.decide_approval(approval_id, ApprovalUpdate(decision="declined")),
                store.stored_verdict(idea.id, 1),
                store.store_verdict(payload, "someone-elses-verdict"),
                store.create_run(
                    RunCreate(
                        run_id=f"run_{uuid4().hex}",
                        user_id=stranger.user_id,
                        workflow=Workflow.VALIDATE,
                        profile_version=stranger_profile.version,
                        budget=budget,
                        parent_run_id=run_id,
                    )
                ),
            ):
                with pytest.raises(ServiceError) as rejected:
                    await request
                assert rejected.value.status == 404
            assert not (await store.cached_verdict(key)).hit

        assert (await http.get(f"/internal/runs/{run_id}")).status_code == 401
        history = await http.get("/internal/history", headers=headers)
        history.raise_for_status()
        assert idea.id in {Idea.model_validate(row).id for row in history.json()}
        compare = await http.get(
            "/internal/compare", params={"a": idea.id, "b": idea.id}, headers=headers
        )
        compare.raise_for_status()
        result = CompareResponse.model_validate(compare.json())
        stranger_headers = {"X-User-Id": stranger.user_id}
        stranger_history = await http.get("/internal/history", headers=stranger_headers)
        assert stranger_history.status_code == 200 and stranger_history.json() == []
        assert (
            await http.get(
                "/internal/compare", params={"a": idea.id, "b": idea.id}, headers=stranger_headers
            )
        ).status_code == 404
        versions = await http.get(f"/internal/ideas/{idea.id}/versions", headers=headers)
        assert versions.json() == [v.model_dump(mode="json") for v in idea.versions]
        scraped = (await http.get("/metrics")).text
        for outcome in ("hit", "miss"):
            assert f'ideaval_profile_verdict_cache_total{{outcome="{outcome}"}}' in scraped
        assert result.a == result.b
        assert (result.a.idea_id, result.a.version, result.a.scores) == (idea.id, 1, verdict.scores)
        assert settings.redis_url is not None
        async with Redis.from_url(settings.redis_url.get_secret_value()) as redis:
            keys = [name async for name in redis.scan_iter(match=f"*{key.split(':')[-1]}*")]
            assert len(keys) == 1
            assert 0 < await redis.ttl(keys[0]) <= 7 * 24 * 3600
            assert await redis.expire(keys[0], 1)
            await asyncio.sleep(1.1)
            assert not await redis.exists(keys[0])
        with owned_by(owner.user_id):
            missed = await store.cached_verdict(key)
            assert not missed.hit and missed.verdict is None

    await restart_profile()
    async with client_for(settings) as (store, _):
        with owned_by(owner.user_id):
            assert await store.stored_verdict(idea.id, 1) == payload
            assert (
                await store.decide_approval(approval_id, ApprovalUpdate(decision="approved"))
                == accepted
            )
            degraded = newer.model_copy(
                update={
                    "updated_at": now + timedelta(seconds=3),
                    "degraded": ["fixture degraded"],
                }
            )
            await store.update_run(
                run_id,
                RunUpdate(status=degraded.status, state=degraded.model_dump(mode="json")),
            )
            with pytest.raises(ServiceError) as refused_cache:
                await store.cache_verdict(key, verdict)
            assert refused_cache.value.status == 409
            completed = degraded.model_copy(
                update={
                    "updated_at": now + timedelta(seconds=4),
                    "status": RunState.COMPLETED,
                }
            )
            await store.update_run(
                run_id,
                RunUpdate(status=completed.status, state=completed.model_dump(mode="json")),
            )
            with pytest.raises(ServiceError) as refused_mutation:
                await store.update_run(run_id, RunUpdate(status=RunState.RUNNING))
            assert refused_mutation.value.status == 409


async def test_concurrent_versions_and_cross_parent_rollback(settings: ProfileSettings) -> None:
    async with client_for(settings) as (store, http):
        owner, stranger = await register(http), await register(http)
        with owned_by(stranger.user_id):
            unrelated = await store.create_idea(
                IdeaCreate(
                    user_id=stranger.user_id, title="Foreign", text="Foreign text", source="own"
                ),
                "idea",
            )
        with owned_by(owner.user_id):
            idea = await store.create_idea(
                IdeaCreate(user_id=owner.user_id, title="Own", text="Own text", source="own"),
                "idea",
            )
            with pytest.raises(ServiceError) as rejected:
                await store.add_version(
                    idea.id,
                    IdeaVersionCreate(
                        text="cross-parent",
                        origin="whatif",
                        parent_version_id=unrelated.versions[0].id,
                    ),
                    "foreign",
                )
            assert rejected.value.status in (404, 422)
            assert len((await store.idea(idea.id)).versions) == 1
            update = IdeaVersionCreate(
                text="Concurrent update",
                origin="whatif",
                parent_version_id=idea.versions[0].id,
            )
            first, second = await asyncio.gather(
                store.add_version(idea.id, update, "concurrent"),
                store.add_version(idea.id, update, "concurrent"),
            )
            assert first == second and first.version == 2
            assert len((await store.idea(idea.id)).versions) == 2


async def test_initial_version_failure_rolls_back_idea_and_retry(settings: ProfileSettings) -> None:
    assert settings.database_url is not None
    engine = create_engine(settings.database_url.get_secret_value(), hide_parameters=True)
    try:
        async with client_for(settings) as (store, http):
            owner = await register(http)
            body = IdeaCreate(
                user_id=owner.user_id,
                source="own",
                title="Rollback unit",
                text="A7 injected version failure",
            )
            with engine.begin() as conn:
                conn.execute(
                    text("""
                    CREATE OR REPLACE FUNCTION profile.a7_test_reject_version() RETURNS trigger
                    LANGUAGE plpgsql AS $$
                    BEGIN
                        IF NEW.body->>'text' = 'A7 injected version failure' THEN
                            RAISE EXCEPTION 'injected version failure';
                        END IF;
                        RETURN NEW;
                    END
                    $$;
                    DROP TRIGGER IF EXISTS a7_test_reject ON profile.idea_versions;
                    CREATE TRIGGER a7_test_reject BEFORE INSERT ON profile.idea_versions
                    FOR EACH ROW EXECUTE FUNCTION profile.a7_test_reject_version();
                """)
                )
            with owned_by(owner.user_id), pytest.raises(ServiceError) as rejected:
                await store.create_idea(body, "rollback")
            assert rejected.value.status is not None and rejected.value.status >= 500
            with engine.begin() as conn:
                assert (
                    conn.scalar(
                        text("SELECT count(*) FROM profile.ideas WHERE owner=:owner"),
                        {"owner": owner.user_id},
                    )
                    == 0
                )
                conn.execute(text("DROP TRIGGER a7_test_reject ON profile.idea_versions"))
            with owned_by(owner.user_id):
                created = await store.create_idea(body, "rollback")
                assert len(created.versions) == 1
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS a7_test_reject ON profile.idea_versions"))
            conn.execute(text("DROP FUNCTION IF EXISTS profile.a7_test_reject_version()"))
        engine.dispose()


async def test_redis_outage_fails_readiness_and_never_returns_hit(
    settings: ProfileSettings,
) -> None:
    offline = settings.model_copy(update={"redis_url": SecretStr("redis://127.0.0.1:1/0")})
    async with client_for(offline) as (store, http):
        assert (await http.get("/ready")).status_code == 503
        owner = await register(http)
        profile = await create_profile(http, owner)
        with owned_by(owner.user_id):
            assert await store.profile(owner.user_id) == profile
            idea = await store.create_idea(
                IdeaCreate(user_id=owner.user_id, source="own", title="Outage", text="Test"),
                "outage",
            )
            with pytest.raises(ServiceError) as unavailable:
                await store.cached_verdict(key_for(idea, profile.version))
            assert unavailable.value.status == 503


async def test_validate_workflow_uses_real_cache_and_profile_version(
    settings: ProfileSettings,
) -> None:
    async with client_for(settings) as (store, http):
        user = await register(http)
        saved_profile = await create_profile(http, user)
        with owned_by(user.user_id):
            idea = await store.create_idea(
                IdeaCreate(user_id=user.user_id, title=IDEA_TITLE, text=IDEA_TEXT, source="own"),
                "validate-cache",
            )
        stack = Stack()

        async def profile_peer(request: httpx.Request) -> httpx.Response:
            return await http.request(
                request.method,
                request.url.raw_path.decode(),
                headers=request.headers,
                content=request.content,
            )

        stack.overrides["profile", "/"] = profile_peer
        m3 = Orchestrator(stack)
        m3.client.headers["X-User-Id"] = user.user_id

        async def run(profile: StudentProfile, version_id: str = idea.versions[0].id) -> Verdict:
            response = await m3.client.post(
                "/runs",
                json={
                    "workflow": "validate",
                    "user_id": user.user_id,
                    "idea_version_id": version_id,
                    "profile": profile.model_dump(mode="json"),
                },
            )
            assert response.status_code == 202, response.text
            run_id = response.json()["run_id"]
            await m3.wait(run_id)
            with owned_by(user.user_id):
                completed = await store.get_run(run_id)
            assert completed.status == RunState.COMPLETED, completed.state
            assert completed.result is not None
            return Verdict.model_validate(completed.result["verdicts"][0])

        try:
            first = await run(saved_profile)
            second = await run(saved_profile)
            assert not first.from_cache
            assert second.from_cache
            assert m3.of_type(second.run_id, RunEventType.CACHE_HIT)
            changed = saved_profile.model_copy(
                update={"hours_per_week": saved_profile.hours_per_week + 1}
            )
            change = await http.put(
                f"/internal/profiles/{user.user_id}",
                headers={"X-User-Id": user.user_id},
                json=changed.model_dump(mode="json"),
            )
            change.raise_for_status()
            updated = StudentProfile.model_validate(change.json())
            assert updated.version == saved_profile.version + 1
            assert await create_profile(http, user) == saved_profile
            with owned_by(user.user_id):
                assert await store.profile(user.user_id) == updated
            third = await run(updated)
            assert not third.from_cache
            assert not any(
                event.data == {"tool": "verdict_cache"}
                for event in m3.of_type(third.run_id, RunEventType.CACHE_HIT)
            )
            with owned_by(user.user_id):
                variant = await store.add_version(
                    idea.id,
                    IdeaVersionCreate(
                        text=f"{IDEA_TEXT} Assume a two-person team.",
                        origin="whatif",
                        parent_version_id=idea.versions[0].id,
                    ),
                    "compare-variant",
                )
                other = await store.create_idea(
                    IdeaCreate(
                        user_id=user.user_id, title=IDEA_TITLE, text=IDEA_TEXT, source="own"
                    ),
                    "compare-other",
                )
            latest = await run(updated, variant.id)
            await run(updated, other.versions[0].id)
            headers = {"X-User-Id": user.user_id}
            history = await http.get("/internal/history", headers=headers)
            assert [row["id"] for row in history.json()] == [other.id, idea.id]
            assert [v["version"] for v in history.json()[1]["versions"]] == [1, 2]
            comparison = await http.get(
                "/internal/compare", params={"a": idea.id, "b": other.id}, headers=headers
            )
            comparison.raise_for_status()
            compared = CompareResponse.model_validate(comparison.json())
            assert (compared.a.idea_id, compared.a.version, compared.a.scores) == (
                idea.id,
                2,
                latest.scores,
            )
            assert (compared.b.idea_id, compared.b.version) == (other.id, 1)
        finally:
            await m3.client.aclose()


async def test_postgres_outage_returns_shared_error_and_unready(settings: ProfileSettings) -> None:
    offline = settings.model_copy(
        update={"database_url": SecretStr("postgresql+psycopg://127.0.0.1:1/a7_test")}
    )
    async with client_for(offline) as (_, http):
        assert (await http.get("/health")).status_code == 200
        assert (await http.get("/ready")).status_code == 503
        uid = str(uuid4())
        response = await http.get(f"/internal/profiles/{uid}", headers={"X-User-Id": uid})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "STORE_UNAVAILABLE"
