"""Full-text search on knowledge chunks.

Adds a stored `tsvector` and a GIN index so retrieval is an index scan instead of a
sequential scan of every chunk in the tenant.

`simple` rather than `english`, deliberately. The English stemmer is a liability for
this data: it normalises away exactly the words a visitor types when asking about a
product ("Mondeo", "Mk4", "brake pads"). `simple` lowercases and splits without
stemming, so nothing that carries meaning is thrown away.

The vector is maintained by a trigger rather than by application code, so a chunk
inserted by psql, a script, or a future ingestion worker is searchable without any
of them knowing this migration exists. Index maintenance done in one place cannot be
forgotten by the others.

Vector search arrives in P2 through Pinecone, in front of this index rather than
replacing it: lexical search stays as the fallback whenever the embedding provider is
unreachable, which is the difference between a degraded answer and no answer.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.config import get_settings

revision: str = "0003_knowledge_search"
down_revision: str | None = "0002_row_level_security"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

schema = get_settings().db_schema

SEARCH_FUNCTION = f"""
CREATE OR REPLACE FUNCTION "{schema}".knowledge_chunk_search_vector()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.search_vector := to_tsvector('simple', coalesce(NEW.content, ''));
    RETURN NEW;
END;
$$
"""


def upgrade() -> None:
    op.execute(f'SET LOCAL search_path TO "{schema}", public')

    op.execute(SEARCH_FUNCTION)
    op.execute(
        f'ALTER TABLE "{schema}".knowledge_chunk '
        "ADD COLUMN IF NOT EXISTS search_vector tsvector"
    )
    # Backfill: the trigger only fires on new writes, so existing rows would be
    # unsearchable until something touched them.
    op.execute(
        f'UPDATE "{schema}".knowledge_chunk '
        "SET search_vector = to_tsvector('simple', coalesce(content, '')) "
        "WHERE search_vector IS NULL"
    )
    op.execute(
        f'CREATE TRIGGER knowledge_chunk_search_vector '
        f'BEFORE INSERT OR UPDATE OF content ON "{schema}".knowledge_chunk '
        "FOR EACH ROW EXECUTE FUNCTION knowledge_chunk_search_vector()"
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_knowledge_chunk_search '
        f'ON "{schema}".knowledge_chunk USING GIN (search_vector)'
    )


def downgrade() -> None:
    op.execute(f'SET LOCAL search_path TO "{schema}", public')
    op.execute(f'DROP INDEX IF EXISTS "{schema}".ix_knowledge_chunk_search')
    op.execute(
        f'DROP TRIGGER IF EXISTS knowledge_chunk_search_vector '
        f'ON "{schema}".knowledge_chunk'
    )
    op.execute(f'ALTER TABLE "{schema}".knowledge_chunk DROP COLUMN IF EXISTS search_vector')
    op.execute(f'DROP FUNCTION IF EXISTS "{schema}".knowledge_chunk_search_vector()')
