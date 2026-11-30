"""Create the app domain and its ownership constraints."""

from alembic import op

revision = "profile_0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE profile.users (
            id uuid PRIMARY KEY, email text UNIQUE NOT NULL, password_hash text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE profile.profiles (
            owner uuid PRIMARY KEY REFERENCES profile.users(id), body jsonb NOT NULL
        );
        CREATE TABLE profile.ideas (
            id text PRIMARY KEY, owner uuid NOT NULL REFERENCES profile.users(id),
            body jsonb NOT NULL, UNIQUE(id, owner)
        );
        CREATE TABLE profile.idea_versions (
            id text PRIMARY KEY, idea_id text NOT NULL REFERENCES profile.ideas(id),
            n integer NOT NULL CHECK (n > 0), parent_id text, body jsonb NOT NULL,
            UNIQUE (idea_id, n), UNIQUE (id, idea_id),
            FOREIGN KEY (parent_id, idea_id) REFERENCES profile.idea_versions(id, idea_id)
        );
        CREATE TABLE profile.runs (
            id text PRIMARY KEY, owner uuid NOT NULL REFERENCES profile.users(id),
            parent_id text, body jsonb NOT NULL, UNIQUE(id, owner),
            FOREIGN KEY (parent_id, owner) REFERENCES profile.runs(id, owner)
        );
        CREATE TABLE profile.approvals (
            id text PRIMARY KEY, run_id text NOT NULL, owner uuid NOT NULL, body jsonb NOT NULL,
            FOREIGN KEY (run_id, owner) REFERENCES profile.runs(id, owner)
        );
        CREATE TABLE profile.verdicts (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id text NOT NULL UNIQUE,
            idea_id text NOT NULL, version_id text NOT NULL, owner uuid NOT NULL,
            body jsonb NOT NULL,
            FOREIGN KEY (run_id, owner) REFERENCES profile.runs(id, owner),
            FOREIGN KEY (idea_id, owner) REFERENCES profile.ideas(id, owner),
            FOREIGN KEY (version_id, idea_id) REFERENCES profile.idea_versions(id, idea_id)
        );
        CREATE INDEX verdicts_versions ON profile.verdicts(version_id, id DESC);
        CREATE INDEX ideas_owner ON profile.ideas(owner);
        CREATE TABLE profile.conversations (
            idea_id text NOT NULL, run_id text NOT NULL, owner uuid NOT NULL, body jsonb NOT NULL,
            PRIMARY KEY (idea_id, run_id),
            FOREIGN KEY (idea_id, owner) REFERENCES profile.ideas(id, owner),
            FOREIGN KEY (run_id, owner) REFERENCES profile.runs(id, owner)
        );
        CREATE TABLE profile.receipts (
            owner uuid NOT NULL REFERENCES profile.users(id),
            scope text NOT NULL, key text NOT NULL,
            request jsonb NOT NULL, response jsonb NOT NULL, PRIMARY KEY(owner, scope, key)
        );
    """)


def downgrade() -> None:
    for table in (
        "receipts",
        "conversations",
        "verdicts",
        "approvals",
        "runs",
        "idea_versions",
        "ideas",
        "profiles",
        "users",
    ):
        op.execute(f"DROP TABLE profile.{table}")
