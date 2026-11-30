"""Typed Profile operations over owner-scoped transactions."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from functools import cache
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import BaseModel
from sqlalchemy import Connection

from common.context import user_id_var
from common.contracts.core import RunState, StudentProfile
from common.contracts.profile import (
    Approval,
    ApprovalCreate,
    ApprovalUpdate,
    ComparedIdea,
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
from common.service import ApiError
from profile_service.repositories import Repository, lock, query

HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
TOKEN = re.compile(r"[A-Za-z0-9_.:-]{1,160}")
TERMINAL = {RunState.COMPLETED, RunState.FAILED, RunState.CANCELLED, RunState.BUDGET_STOPPED}
TRANSITIONS = {
    RunState.QUEUED: {RunState.RUNNING, *TERMINAL},
    RunState.RUNNING: {RunState.AWAITING_INPUT, RunState.AWAITING_APPROVAL, *TERMINAL},
    RunState.AWAITING_INPUT: {RunState.RUNNING, *TERMINAL},
    RunState.AWAITING_APPROVAL: {RunState.RUNNING, *TERMINAL},
}


def missing() -> ApiError:
    return ApiError(404, "NOT_FOUND", "Record not found")


def conflict(message: str) -> ApiError:
    return ApiError(409, "CONFLICT", message)


def owner(expected: str | None = None) -> str:
    value = user_id_var.get()
    if value is None:
        raise ApiError(401, "IDENTITY_REQUIRED", "Trusted X-User-Id is required")
    try:
        value = str(UUID(value))
    except ValueError:
        raise missing() from None
    if expected is not None and expected != value:
        raise missing()
    return value


@cache
def dummy_hash() -> str:
    return HASHER.hash("unregistered-account-verification")


def load[T: BaseModel](model: type[T], body: object) -> T:
    if body is None:
        raise missing()
    return model.model_validate(body)


def owned(conn: Connection, table: str, identity: str, uid: str) -> dict:
    # table is supplied only by service code.
    value = query(
        conn,
        f"SELECT body FROM profile.{table} WHERE id=:id AND owner=:owner",
        id=identity,
        owner=uid,
    ).scalar()
    if value is None:
        raise missing()
    return dict(value)


class ProfileService:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository

    def register(self, body: UserCredentials) -> User:
        email = body.email.strip().casefold()
        if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ApiError(422, "INVALID_EMAIL", "Invalid email address")
        new = User(user_id=str(uuid4()), email=email)
        password_hash = HASHER.hash(body.password)
        with self.repository.engine.begin() as conn:
            created = query(
                conn,
                """
                INSERT INTO profile.users(id,email,password_hash) VALUES(:id,:email,:digest)
                ON CONFLICT(email) DO NOTHING RETURNING id
            """,
                id=new.user_id,
                email=email,
                digest=password_hash,
            ).scalar()
            if created is None:
                raise conflict("Account already exists")
        return new

    def verify(self, body: UserCredentials) -> User:
        with self.repository.engine.connect() as conn:
            row = (
                query(
                    conn,
                    "SELECT id,email,password_hash FROM profile.users WHERE email=:email",
                    email=body.email.strip().casefold(),
                )
                .mappings()
                .first()
            )
        valid: bool
        try:
            valid = HASHER.verify(row["password_hash"] if row else dummy_hash(), body.password)
        except VerificationError:
            valid = False
        if row is None or not valid:
            raise ApiError(401, "INVALID_CREDENTIALS", "Invalid credentials")
        return User(user_id=str(row["id"]), email=row["email"])

    def write[T: BaseModel](
        self,
        uid: str,
        scope: str,
        key: str | None,
        request: BaseModel,
        result: type[T],
        action: Callable[[Connection], T],
    ) -> T:
        if key is not None and not TOKEN.fullmatch(key):
            raise ApiError(422, "INVALID_KEY", "Invalid idempotency key")
        with self.repository.engine.begin() as conn:
            lock(conn, f"profile-owner:{uid}")
            values = {"uid": uid, "scope": scope, "key": key}
            if key is not None:
                prior = (
                    query(
                        conn,
                        """
                    SELECT request,response FROM profile.receipts
                    WHERE owner=:uid AND scope=:scope AND key=:key
                """,
                        **values,
                    )
                    .mappings()
                    .first()
                )
                if prior:
                    if prior["request"] != request.model_dump(mode="json"):
                        raise conflict("Idempotency key was used for a different request")
                    return load(result, prior["response"])
            reply = action(conn)
            if key is not None:
                query(
                    conn,
                    """
                    INSERT INTO profile.receipts VALUES
                    (:uid,:scope,:key,CAST(:request AS jsonb),CAST(:response AS jsonb))
                """,
                    **values,
                    request=request.model_dump_json(),
                    response=reply.model_dump_json(),
                )
            return reply

    def profile(self, user_id: str) -> StudentProfile:
        uid = owner(user_id)
        with self.repository.engine.connect() as conn:
            return load(
                StudentProfile,
                query(
                    conn,
                    """
                SELECT body FROM profile.profiles WHERE owner=:uid
            """,
                    uid=uid,
                ).scalar(),
            )

    def save_profile(self, user_id: str, body: StudentProfile) -> StudentProfile:
        uid = owner(user_id)
        if body.user_id != uid:
            raise missing()

        def save(conn: Connection) -> StudentProfile:
            if not query(conn, "SELECT id FROM profile.users WHERE id=:uid", uid=uid).scalar():
                raise missing()
            current = query(
                conn,
                """
                SELECT body FROM profile.profiles WHERE owner=:uid
            """,
                uid=uid,
            ).scalar()
            if current and StudentProfile.model_validate(current).model_dump(
                exclude={"version"}
            ) == body.model_dump(exclude={"version"}):
                return load(StudentProfile, current)
            updated = body.model_copy(update={"version": current["version"] + 1 if current else 1})
            query(
                conn,
                """
                INSERT INTO profile.profiles VALUES(:uid,CAST(:body AS jsonb))
                ON CONFLICT(owner) DO UPDATE SET body=EXCLUDED.body
            """,
                uid=uid,
                body=updated.model_dump_json(),
            )
            return updated

        return self.write(uid, "profile", None, body, StudentProfile, save)

    @staticmethod
    def idea_at(conn: Connection, idea_id: str, uid: str) -> Idea:
        body = owned(conn, "ideas", idea_id, uid)
        versions = (
            query(
                conn,
                """
            SELECT body FROM profile.idea_versions WHERE idea_id=:idea ORDER BY n
        """,
                idea=idea_id,
            )
            .scalars()
            .all()
        )
        return Idea.model_validate({**body, "versions": versions})

    @staticmethod
    def insert_version(conn: Connection, version: IdeaVersion) -> None:
        query(
            conn,
            """
            INSERT INTO profile.idea_versions VALUES(:id,:idea,:n,:parent,CAST(:body AS jsonb))
        """,
            id=version.id,
            idea=version.idea_id,
            n=version.version,
            parent=version.parent_version_id,
            body=version.model_dump_json(),
        )

    def create_idea(self, body: IdeaCreate, key: str | None) -> Idea:
        uid = owner(body.user_id)

        def create(conn: Connection) -> Idea:
            if not query(conn, "SELECT id FROM profile.users WHERE id=:uid", uid=uid).scalar():
                raise missing()
            now = datetime.now(UTC)
            idea = Idea(
                id=f"idea_{uuid4().hex}",
                user_id=uid,
                title=body.title,
                source=body.source,
                niche_id=body.niche_id,
                created_at=now,
            )
            query(
                conn,
                "INSERT INTO profile.ideas VALUES(:id,:uid,CAST(:body AS jsonb))",
                id=idea.id,
                uid=uid,
                body=idea.model_dump_json(),
            )
            version = IdeaVersion(
                id=f"version_{uuid4().hex}",
                idea_id=idea.id,
                version=1,
                text=body.text,
                origin="initial",
                created_at=now,
            )
            self.insert_version(conn, version)
            return idea.model_copy(update={"versions": [version]})

        return self.write(uid, "ideas", key, body, Idea, create)

    def idea(self, idea_id: str) -> Idea:
        uid = owner()
        with self.repository.engine.connect() as conn:
            return self.idea_at(conn, idea_id, uid)

    def idea_of_version(self, version_id: str) -> Idea:
        uid = owner()
        with self.repository.engine.connect() as conn:
            idea_id = query(
                conn,
                """
                SELECT v.idea_id FROM profile.idea_versions v JOIN profile.ideas i ON i.id=v.idea_id
                WHERE v.id=:id AND i.owner=:uid
            """,
                id=version_id,
                uid=uid,
            ).scalar()
            if idea_id is None:
                raise missing()
            return self.idea_at(conn, idea_id, uid)

    def add_version(self, idea_id: str, body: IdeaVersionCreate, key: str | None) -> IdeaVersion:
        uid = owner()

        def add(conn: Connection) -> IdeaVersion:
            idea = self.idea_at(conn, idea_id, uid)
            if body.origin == "initial" or body.parent_version_id is None:
                raise ApiError(
                    422, "INVALID_PARENT", "A revision needs a parent and revision origin"
                )
            if body.parent_version_id not in {version.id for version in idea.versions}:
                raise missing()
            version = IdeaVersion(
                **body.model_dump(),
                id=f"version_{uuid4().hex}",
                idea_id=idea_id,
                version=idea.versions[-1].version + 1,
                created_at=datetime.now(UTC),
            )
            self.insert_version(conn, version)
            return version

        return self.write(uid, f"version:{idea_id}", key, body, IdeaVersion, add)

    def history(self) -> list[Idea]:
        uid = owner()
        with self.repository.engine.connect().execution_options(
            isolation_level="REPEATABLE READ"
        ) as conn:
            ids = (
                query(
                    conn,
                    """
                SELECT id FROM profile.ideas WHERE owner=:uid ORDER BY body->>'created_at' DESC,id
            """,
                    uid=uid,
                )
                .scalars()
                .all()
            )
            return [self.idea_at(conn, idea_id, uid) for idea_id in ids]

    def create_run(self, body: RunCreate) -> RunRecord:
        uid = owner(body.user_id)

        def create(conn: Connection) -> RunRecord:
            lock(conn, f"profile-run:{body.run_id}")
            current = (
                query(conn, "SELECT owner,body FROM profile.runs WHERE id=:id", id=body.run_id)
                .mappings()
                .first()
            )
            if current:
                if str(current["owner"]) != uid:
                    raise missing()
                previous = load(RunRecord, current["body"])
                if (
                    RunCreate.model_validate(
                        previous.model_dump(include=set(RunCreate.model_fields))
                    )
                    != body
                ):
                    raise conflict("Run already exists with different inputs")
                return previous
            if not query(
                conn, "SELECT owner FROM profile.profiles WHERE owner=:uid", uid=uid
            ).scalar():
                raise missing()
            if body.parent_run_id:
                owned(conn, "runs", body.parent_run_id, uid)
            run = RunRecord(
                **body.model_dump(), status=RunState.QUEUED, created_at=datetime.now(UTC)
            )
            query(
                conn,
                "INSERT INTO profile.runs VALUES(:id,:uid,:parent,CAST(:body AS jsonb))",
                id=run.run_id,
                uid=uid,
                parent=run.parent_run_id,
                body=run.model_dump_json(),
            )
            return run

        return self.write(uid, "runs", None, body, RunRecord, create)

    def run(self, run_id: str) -> RunRecord:
        uid = owner()
        with self.repository.engine.connect() as conn:
            return load(RunRecord, owned(conn, "runs", run_id, uid))

    def update_run(self, run_id: str, patch: RunUpdate) -> RunRecord:
        uid = owner()

        def update(conn: Connection) -> RunRecord:
            old = load(RunRecord, owned(conn, "runs", run_id, uid))
            changes = patch.model_dump(exclude_unset=True, exclude_none=True)
            if "result" in patch.model_fields_set:
                changes["result"] = patch.result
            new = RunRecord.model_validate({**old.model_dump(), **changes})
            if new == old:
                return old
            if old.status in TERMINAL or (
                new.status != old.status and new.status not in TRANSITIONS.get(old.status, set())
            ):
                raise conflict("Invalid run transition")
            if old.state and patch.state is None:
                raise conflict("A new checkpoint is required")
            if patch.state is not None:
                self.validate_checkpoint(conn, uid, old, new)
            query(
                conn,
                "UPDATE profile.runs SET body=CAST(:body AS jsonb) WHERE id=:id",
                body=new.model_dump_json(),
                id=run_id,
            )
            return new

        return self.write(uid, f"run:{run_id}", None, patch, RunRecord, update)

    @staticmethod
    def validate_checkpoint(conn: Connection, uid: str, old: RunRecord, new: RunRecord) -> None:
        def stamp(state: dict) -> datetime:
            try:
                dt = datetime.fromisoformat(state["updated_at"])
                if dt.tzinfo is None:
                    raise ValueError
                return dt
            except (KeyError, TypeError, ValueError):
                raise ApiError(
                    422, "INVALID_CHECKPOINT", "Checkpoint needs an aware timestamp"
                ) from None

        state = new.state
        updated = stamp(state)
        if old.state and updated <= stamp(old.state):
            raise conflict("Checkpoint is stale")
        if (
            state.get("user_id", uid),
            state.get("workflow", old.workflow),
            state.get("status", new.status),
        ) != (uid, old.workflow, new.status):
            raise ApiError(
                422, "INVALID_CHECKPOINT", "Checkpoint identity or status does not match"
            )
        if state.get("parent_run_id", old.parent_run_id) != old.parent_run_id:
            raise ApiError(422, "INVALID_CHECKPOINT", "Checkpoint parent run does not match")
        idea_id, version_id = state.get("idea_id"), state.get("idea_version_id")
        if idea_id is not None:
            if not isinstance(idea_id, str) or not isinstance(version_id, str):
                raise ApiError(422, "INVALID_CHECKPOINT", "Checkpoint needs an idea and version")
            idea = ProfileService.idea_at(conn, idea_id, uid)
            version = next((v for v in idea.versions if v.id == version_id), None)
            if version is None:
                raise missing()
            if state.get("version", version.version) != version.version:
                raise ApiError(422, "INVALID_CHECKPOINT", "Checkpoint version does not match")
            if old.state.get("idea_id", idea_id) != idea_id:
                raise conflict("Checkpoint cannot move to a different idea")
            pending = state.get("pending")
            if isinstance(pending, dict) and pending.get("kind") == "question":
                ProfileService.append_turn(
                    conn,
                    uid,
                    old.run_id,
                    idea_id,
                    {
                        "kind": "questions",
                        "questions": pending.get("questions", []),
                    },
                )
            if state.get("clarified") and version.origin == "clarify":
                ProfileService.append_turn(
                    conn,
                    uid,
                    old.run_id,
                    idea_id,
                    {
                        "kind": "clarification",
                        "idea_version_id": version.id,
                    },
                )

    @staticmethod
    def append_turn(conn: Connection, uid: str, run_id: str, idea_id: str, turn: dict) -> None:
        params = {"idea": idea_id, "run": run_id, "uid": uid}
        turns = (
            query(
                conn,
                """
            SELECT body FROM profile.conversations
            WHERE idea_id=:idea AND run_id=:run AND owner=:uid
        """,
                **params,
            ).scalar()
            or []
        )
        if turn in turns:
            return
        query(
            conn,
            """
            INSERT INTO profile.conversations VALUES(:idea,:run,:uid,CAST(:body AS jsonb))
            ON CONFLICT(idea_id,run_id) DO UPDATE SET body=EXCLUDED.body
        """,
            **params,
            body=json.dumps([*turns, turn]),
        )

    def conversation(self, idea_id: str, run_id: str) -> list[dict]:
        uid = owner()
        with self.repository.engine.connect() as conn:
            owned(conn, "ideas", idea_id, uid)
            owned(conn, "runs", run_id, uid)
            turns = query(
                conn,
                """
                SELECT body FROM profile.conversations
                WHERE idea_id=:idea AND run_id=:run AND owner=:uid
            """,
                idea=idea_id,
                run=run_id,
                uid=uid,
            ).scalar()
            if turns is None:
                raise missing()
            return list(turns)

    def create_approval(self, body: ApprovalCreate) -> Approval:
        uid = owner()

        def create(conn: Connection) -> Approval:
            owned(conn, "runs", body.run_id, uid)
            approval_id = body.request.approval_id
            lock(conn, f"profile-approval:{approval_id}")
            row = (
                query(conn, "SELECT owner,body FROM profile.approvals WHERE id=:id", id=approval_id)
                .mappings()
                .first()
            )
            if row:
                if str(row["owner"]) != uid:
                    raise missing()
                previous = load(Approval, row["body"])
                if (previous.run_id, previous.request) != (body.run_id, body.request):
                    raise conflict("Approval already exists with different inputs")
                return previous
            approval = Approval(**body.model_dump(), decision="pending")
            query(
                conn,
                """
                INSERT INTO profile.approvals VALUES(:id,:run,:uid,CAST(:body AS jsonb))
            """,
                id=approval_id,
                run=body.run_id,
                uid=uid,
                body=approval.model_dump_json(),
            )
            return approval

        return self.write(uid, "approvals", None, body, Approval, create)

    def decide(self, approval_id: str, body: ApprovalUpdate) -> Approval:
        uid = owner()

        def decide(conn: Connection) -> Approval:
            previous = load(Approval, owned(conn, "approvals", approval_id, uid))
            if previous.decision != "pending":
                if previous.decision != body.decision:
                    raise conflict("Approval was already decided")
                return previous
            run = load(RunRecord, owned(conn, "runs", previous.run_id, uid))
            if run.status in TERMINAL:
                raise conflict("Run is already terminal")
            approval = previous.model_copy(
                update={"decision": body.decision, "decided_at": datetime.now(UTC)}
            )
            query(
                conn,
                "UPDATE profile.approvals SET body=CAST(:body AS jsonb) WHERE id=:id",
                body=approval.model_dump_json(),
                id=approval_id,
            )
            return approval

        return self.write(uid, "approval-decision", None, body, Approval, decide)

    def store_verdict(self, body: VerdictStore, key: str | None) -> VerdictStored:
        uid = owner()
        card = body.verdict

        def save(conn: Connection) -> VerdictStored:
            idea = self.idea_at(conn, card.idea_id, uid)
            run = load(RunRecord, owned(conn, "runs", card.run_id, uid))
            if not any(
                v.id == body.idea_version_id and v.version == card.version for v in idea.versions
            ):
                raise ApiError(422, "INVALID_VERSION", "Verdict does not match the idea version")
            if run.state.get("idea_version_id", body.idea_version_id) != body.idea_version_id:
                raise conflict("Verdict does not match the run checkpoint")
            existing = query(
                conn, "SELECT body FROM profile.verdicts WHERE run_id=:run", run=card.run_id
            ).scalar()
            if existing is not None and load(VerdictStore, existing) != body:
                raise conflict("Run already has a different verdict")
            if existing is None:
                query(
                    conn,
                    """
                    INSERT INTO profile.verdicts(run_id,idea_id,version_id,owner,body)
                    VALUES(:run,:idea,:version,:uid,CAST(:body AS jsonb))
                """,
                    run=card.run_id,
                    idea=card.idea_id,
                    version=body.idea_version_id,
                    uid=uid,
                    body=body.model_dump_json(),
                )
            return VerdictStored(verdict_id=f"verdict_{card.run_id}")

        return self.write(uid, "verdict", key, body, VerdictStored, save)

    @staticmethod
    def verdict_at(conn: Connection, uid: str, idea_id: str, version: int | None) -> VerdictStore:
        return load(
            VerdictStore,
            query(
                conn,
                """
            SELECT d.body FROM profile.verdicts d JOIN profile.idea_versions v ON v.id=d.version_id
            WHERE d.owner=:uid AND d.idea_id=:idea AND (CAST(:n AS integer) IS NULL OR v.n=:n)
            ORDER BY v.n DESC,d.id DESC LIMIT 1
        """,
                uid=uid,
                idea=idea_id,
                n=version,
            ).scalar(),
        )

    def verdict(self, idea_id: str, version: int) -> VerdictStore:
        uid = owner()
        with self.repository.engine.connect() as conn:
            return self.verdict_at(conn, uid, idea_id, version)

    def verdict_from_run(self, run_id: str) -> VerdictStore:
        uid = owner()
        with self.repository.engine.connect() as conn:
            return load(
                VerdictStore,
                query(
                    conn,
                    """
                SELECT body FROM profile.verdicts WHERE run_id=:id AND owner=:uid
            """,
                    id=run_id,
                    uid=uid,
                ).scalar(),
            )

    def compare(self, a: str, b: str) -> CompareResponse:
        uid = owner()
        with self.repository.engine.connect().execution_options(
            isolation_level="REPEATABLE READ"
        ) as conn:

            def comparison(identity: str) -> ComparedIdea:
                idea = self.idea_at(conn, identity, uid)
                card = self.verdict_at(conn, uid, identity, None).verdict
                return ComparedIdea(
                    idea_id=idea.id,
                    title=idea.title,
                    verdict=card.verdict,
                    overall_score=card.score,
                    scores=card.scores,
                    version=card.version,
                )

            return CompareResponse(a=comparison(a), b=comparison(b))
