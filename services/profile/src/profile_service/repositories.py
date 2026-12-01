"""PostgreSQL transactions and relational reads for Profile."""

import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import URL, CursorResult

from common.contracts.profile import Idea, IdeaVersion, VerdictStore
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
