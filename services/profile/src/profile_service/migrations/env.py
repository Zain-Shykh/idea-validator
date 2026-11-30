from alembic import context
from sqlalchemy import create_engine, text

engine = create_engine(context.config.attributes["url"])
try:
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(197331009)"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS profile"))
        context.configure(connection=conn, version_table_schema="profile")
        context.run_migrations()
finally:
    engine.dispose()
