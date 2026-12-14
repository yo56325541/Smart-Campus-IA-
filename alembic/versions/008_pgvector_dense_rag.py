"""Dense RAG: document chunk embeddings stored as pgvector `vector`

Revision ID: 008_pgvector_dense_rag
Revises: 007_notifications_history
Create Date: 2026-12-12 12:00:00.000000

The extension must be available in the PostgreSQL image (pgvector/pgvector:pg16). CREATE EXTENSION needs a
superuser when the extension is not yet installed in the database.
Embeddings of the former lexical hashing index and of the hybrid index are removed: they are derived data,
rebuilt from official_documents by the vector synchronisation.
"""
from typing import Sequence, Union

from alembic import op


revision: str = '008_pgvector_dense_rag'
down_revision: Union[str, None] = '007_notifications_history'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("DELETE FROM document_chunks WHERE embedding_model LIKE 'local-%' OR embedding_model LIKE 'hybrid-%'")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector USING (embedding::text)::vector")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_hnsw_1024")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE json USING (embedding::text)::json")
