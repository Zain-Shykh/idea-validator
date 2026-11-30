from alembic import context
from sqlalchemy import create_engine, text

engine = create_engine(context.config.attributes["url"], connect_args={"connect_timeout": 5})
try:
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(197331005)"))
        connection.execute(text("CREATE SCHEMA IF NOT EXISTS kb"))
        context.configure(connection=connection, version_table_schema="kb")
        context.run_migrations()
finally:
    engine.dispose()
