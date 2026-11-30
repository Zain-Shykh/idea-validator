"""Database transactions and Redis adapters for the Profile service."""

from typing import Any

from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import URL, CursorResult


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


def lock(conn: Connection, key: str) -> None:
    query(conn, "SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))", key=key)
