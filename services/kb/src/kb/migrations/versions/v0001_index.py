"""Initial pgvector index, provenance and atomic ingestion receipts."""

from alembic import op

revision = "kb_0001"
down_revision = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
        CREATE TABLE kb.cards (
            id text PRIMARY KEY, canonical_url text NOT NULL UNIQUE,
            name_key text NOT NULL, card jsonb NOT NULL,
            published_at date, niches text[] NOT NULL DEFAULT '{}',
            content_hash text NOT NULL
        )
    """)
    op.execute("CREATE INDEX cards_name_key ON kb.cards(name_key)")
    op.execute("CREATE INDEX cards_niches ON kb.cards USING gin(niches)")
    op.execute("""
        CREATE TABLE kb.raw_items (
            sequence bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
            source text NOT NULL, external_id text NOT NULL,
            card_id text NOT NULL REFERENCES kb.cards(id),
            item jsonb NOT NULL, fetched_at timestamptz NOT NULL,
            PRIMARY KEY (source, external_id)
        )
    """)
    op.execute("CREATE INDEX raw_items_card_source ON kb.raw_items(card_id, source)")
    op.execute("""
        CREATE TABLE kb.chunks (
            id text PRIMARY KEY, card_id text NOT NULL REFERENCES kb.cards(id) ON DELETE CASCADE,
            position integer NOT NULL, excerpt text NOT NULL,
            embedding vector(384) NOT NULL,
            terms tsvector GENERATED ALWAYS AS (to_tsvector('english', excerpt)) STORED,
            UNIQUE (card_id, position)
        )
    """)
    op.execute("CREATE INDEX chunks_terms ON kb.chunks USING gin(terms)")
    op.execute(
        "CREATE INDEX chunks_embedding ON kb.chunks USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute("""
        CREATE TABLE kb.ingestion_runs (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            request_key text UNIQUE, fingerprint text NOT NULL,
            finished_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            result jsonb NOT NULL
        )
    """)
    op.execute(
        "CREATE TABLE kb.index_state (singleton boolean PRIMARY KEY CHECK (singleton), "
        "version bigint NOT NULL)"
    )
    op.execute("INSERT INTO kb.index_state VALUES (true, 0)")


def downgrade() -> None:
    for table in ("index_state", "ingestion_runs", "chunks", "raw_items", "cards"):
        op.execute(f"DROP TABLE kb.{table}")
