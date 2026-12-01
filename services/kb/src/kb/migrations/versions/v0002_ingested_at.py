"""Store collection and ingestion times separately."""

from alembic import op

revision = "kb_0002"
down_revision = "kb_0001"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE kb.raw_items ADD COLUMN ingested_at timestamptz DEFAULT clock_timestamp()
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE kb.raw_items DROP COLUMN ingested_at")
