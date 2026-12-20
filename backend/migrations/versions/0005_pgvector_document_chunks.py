"""Create the pgvector-backed CivicBridge document chunk table.

Revision ID: 0005_pgvector_document_chunks
Revises: 0004_document_validity
"""
from alembic import op
from sqlalchemy import text

revision = "0005_pgvector_document_chunks"
down_revision = "0004_document_validity"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # Supabase commonly enables extensions in the extensions schema.
        op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions")
        op.execute("""CREATE TABLE IF NOT EXISTS document_chunks (
            chunk_id VARCHAR(36) PRIMARY KEY,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            document_version INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding extensions.vector(384) NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_document_chunks_position UNIQUE (document_id, document_version, chunk_index)
        )""")
        op.execute("CREATE INDEX IF NOT EXISTS ix_document_chunks_document_version ON document_chunks (document_id, document_version)")
        op.execute("CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_cosine ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)")
    elif bind.dialect.name == "sqlite":
        op.execute("""CREATE TABLE IF NOT EXISTS document_chunks (
            chunk_id VARCHAR(36) PRIMARY KEY,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            document_version INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding TEXT NOT NULL,
            metadata TEXT NOT NULL DEFAULT '{}',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_document_chunks_position UNIQUE (document_id, document_version, chunk_index)
        )""")
        op.execute("CREATE INDEX IF NOT EXISTS ix_document_chunks_document_version ON document_chunks (document_id, document_version)")
    else:
        raise RuntimeError("The pgvector migration supports PostgreSQL and SQLite only")


def downgrade():
    op.execute("DROP TABLE IF EXISTS document_chunks")
    # Keep the vector extension because another application object may use it.
