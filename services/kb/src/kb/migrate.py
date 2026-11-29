"""Upgrade only the dedicated knowledge-base schema."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from kb.settings import Settings


def upgrade(raw_url: URL | str) -> None:
    url = make_url(raw_url).set(drivername="postgresql+psycopg")
    admin = create_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )
    try:
        with admin.connect() as conn:
            conn.execute(text("SELECT pg_advisory_lock(197331004)"))
            if not conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname=:name"), {"name": url.database}
            ).scalar():
                name = conn.dialect.identifier_preparer.quote(url.database or "")
                conn.execute(text(f"CREATE DATABASE {name}"))
            conn.execute(text("SELECT pg_advisory_unlock(197331004)"))
    finally:
        admin.dispose()
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    config.attributes["url"] = url
    command.upgrade(config, "head")


def main() -> None:
    url = Settings().db_url()
    if url is None:
        raise SystemExit("Configure KB_DATABASE_URL or POSTGRES_HOST")
    upgrade(url)


if __name__ == "__main__":
    main()
