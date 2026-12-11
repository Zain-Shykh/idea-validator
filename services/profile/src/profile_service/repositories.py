"""PostgreSQL transactions and relational reads for Profile."""

import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from pydantic import BaseModel
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import URL, CursorResult, RowMapping

from common.contracts.core import StudentProfile
from common.contracts.profile import (
    Approval,
    Idea,
    IdeaVersion,
    RunRecord,
    VerdictStore,
)
from common.service import ApiError


def query(conn: Connection, sql: str, **values: Any) -> CursorResult[Any]:
    return conn.execute(text(sql), values)


class Repository:
    def __init__(self, url: URL) -> None:
        self.engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=0,
            hide_parameters=True,
            connect_args={"connect_timeout": 3, "options": "-c statement_timeout=8000"},
        )

    def begin(self) -> AbstractContextManager[Connection]:
        return self.engine.begin()

    def read(self, *, repeatable: bool = False) -> Connection:
        conn = self.engine.connect()
        return conn.execution_options(isolation_level="REPEATABLE READ") if repeatable else conn

    def ready(self) -> bool:
        with self.engine.connect() as conn:
            return (
                query(conn, "SELECT version_num FROM profile.alembic_version").scalar()
                == "profile_0001"
            )

    def write[T: BaseModel](
        self,
        uid: str,
        scope: str,
        key: str | None,
        request: BaseModel,
        result: type[T],
        action: Callable[[Connection], T],
    ) -> T:
        with self.engine.begin() as conn:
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
                        raise ApiError(
                            409, "CONFLICT", "Idempotency key was used for a different request"
                        )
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


def lock(conn: Connection, key: str) -> None:
    query(conn, "SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))", key=key)


def missing() -> ApiError:
    return ApiError(404, "NOT_FOUND", "Record not found")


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


def append_turn(conn: Connection, uid: str, run_id: str, idea_id: str, turn: dict) -> None:
    params = {"idea": idea_id, "run": run_id, "uid": uid}
    turns = turns_of(conn, uid, run_id, idea_id) or []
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


def insert_user(conn: Connection, user_id: str, email: str, digest: str) -> bool:
    """False when the email is already registered."""
    sql = """INSERT INTO profile.users(id,email,password_hash) VALUES(:id,:email,:digest)
        ON CONFLICT(email) DO NOTHING RETURNING id"""
    return query(conn, sql, id=user_id, email=email, digest=digest).scalar() is not None


def user_by_email(conn: Connection, email: str) -> RowMapping | None:
    sql = "SELECT id,email,password_hash FROM profile.users WHERE email=:email"
    return query(conn, sql, email=email).mappings().first()


def user_exists(conn: Connection, uid: str) -> bool:
    return query(conn, "SELECT id FROM profile.users WHERE id=:uid", uid=uid).scalar() is not None


def profile_body(conn: Connection, uid: str) -> dict | None:
    return query(conn, "SELECT body FROM profile.profiles WHERE owner=:uid", uid=uid).scalar()


def has_profile(conn: Connection, uid: str) -> bool:
    return profile_body(conn, uid) is not None


def upsert_profile(conn: Connection, uid: str, profile: StudentProfile) -> None:
    sql = """INSERT INTO profile.profiles VALUES(:uid,CAST(:body AS jsonb))
        ON CONFLICT(owner) DO UPDATE SET body=EXCLUDED.body"""
    query(conn, sql, uid=uid, body=profile.model_dump_json())


def insert_idea(conn: Connection, idea: Idea, uid: str) -> None:
    sql = "INSERT INTO profile.ideas VALUES(:id,:uid,CAST(:body AS jsonb))"
    query(conn, sql, id=idea.id, uid=uid, body=idea.model_dump_json())


def idea_id_of_version(conn: Connection, version_id: str, uid: str) -> str | None:
    sql = """SELECT v.idea_id FROM profile.idea_versions v
        JOIN profile.ideas i ON i.id=v.idea_id WHERE v.id=:id AND i.owner=:uid"""
    return query(conn, sql, id=version_id, uid=uid).scalar()


def idea_ids(conn: Connection, uid: str) -> list[str]:
    sql = "SELECT id FROM profile.ideas WHERE owner=:uid ORDER BY body->>'created_at' DESC,id"
    return list(query(conn, sql, uid=uid).scalars().all())


def run_row(conn: Connection, run_id: str) -> RowMapping | None:
    sql = "SELECT owner,body FROM profile.runs WHERE id=:id"
    return query(conn, sql, id=run_id).mappings().first()


def insert_run(conn: Connection, run: RunRecord, uid: str) -> None:
    query(
        conn,
        "INSERT INTO profile.runs VALUES(:id,:uid,:parent,CAST(:body AS jsonb))",
        id=run.run_id,
        uid=uid,
        parent=run.parent_run_id,
        body=run.model_dump_json(),
    )


def save_run(conn: Connection, run_id: str, run: RunRecord) -> None:
    sql = "UPDATE profile.runs SET body=CAST(:body AS jsonb) WHERE id=:id"
    query(conn, sql, body=run.model_dump_json(), id=run_id)


def turns_of(conn: Connection, uid: str, run_id: str, idea_id: str) -> list[dict] | None:
    sql = """SELECT body FROM profile.conversations
        WHERE idea_id=:idea AND run_id=:run AND owner=:uid"""
    return query(conn, sql, idea=idea_id, run=run_id, uid=uid).scalar()


def approval_row(conn: Connection, approval_id: str) -> RowMapping | None:
    sql = "SELECT owner,body FROM profile.approvals WHERE id=:id"
    return query(conn, sql, id=approval_id).mappings().first()


def insert_approval(conn: Connection, approval: Approval, uid: str) -> None:
    query(
        conn,
        "INSERT INTO profile.approvals VALUES(:id,:run,:uid,CAST(:body AS jsonb))",
        id=approval.request.approval_id,
        run=approval.run_id,
        uid=uid,
        body=approval.model_dump_json(),
    )


def save_approval(conn: Connection, approval_id: str, approval: Approval) -> None:
    sql = "UPDATE profile.approvals SET body=CAST(:body AS jsonb) WHERE id=:id"
    query(conn, sql, body=approval.model_dump_json(), id=approval_id)


def run_verdict(conn: Connection, run_id: str, uid: str | None = None) -> dict | None:
    """``uid`` limits the read to its owner."""
    sql = """SELECT body FROM profile.verdicts
        WHERE run_id=:run AND (CAST(:uid AS text) IS NULL OR CAST(owner AS text)=:uid)"""
    return query(conn, sql, run=run_id, uid=uid).scalar()


def insert_verdict(conn: Connection, body: VerdictStore, uid: str) -> None:
    sql = """INSERT INTO profile.verdicts(run_id,idea_id,version_id,owner,body)
        VALUES(:run,:idea,:version,:uid,CAST(:body AS jsonb))"""
    query(
        conn,
        sql,
        run=body.verdict.run_id,
        idea=body.verdict.idea_id,
        version=body.idea_version_id,
        uid=uid,
        body=body.model_dump_json(),
    )
