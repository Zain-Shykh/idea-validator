"""Upgrade the dedicated app database without modifying KB or Ops."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from profile_service.settings import ProfileSettings


def upgrade(raw_url: str | URL) -> None:
    url = make_url(raw_url).set(drivername="postgresql+psycopg")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text("SELECT pg_advisory_lock(197331008)"))
            if not conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname=:db"), {"db": url.database}
            ):
                name = conn.dialect.identifier_preparer.quote(url.database or "")
                conn.execute(text(f"CREATE DATABASE {name}"))
    finally:
        admin.dispose()
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    cfg.attributes["url"] = url
    command.upgrade(cfg, "head")


if __name__ == "__main__":
    database = ProfileSettings().database()
    if database is None:
        raise SystemExit("Configure PROFILE_DATABASE_URL or POSTGRES_HOST")
    upgrade(database)
