"""Retrieval over a tenant's own content.

Hybrid by design, and the order matters: vector search first, Postgres full-text as
the fallback.

The reason is availability rather than elegance. Vector search is a network call to
hosted inference; when it is slow, rate limited or unreachable, a lexical search over
the same chunks still answers the question, just less well for phrasings that share
no keywords with the document. The fallback is not a nice-to-have second opinion, it
is the difference between a degraded answer and no answer, so it runs on the same
data and needs no index of its own beyond the GIN one in migration 0003.

Scores from the two are not comparable — cosine similarity and `ts_rank_cd` are
different scales — so they are never blended into one ranking. Whichever produced the
result is recorded on the passage instead, because a report that mixes the two
numbers produces numbers that mean nothing.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.embeddings import EmbeddingClient
from app.integrations.vector_store import VectorStore
from app.llm.base import LLMUnavailable
from app.logging import get_logger

logger = get_logger("app.services.retrieval")

# How many chunks a turn may see. Small on purpose: every extra chunk is context the
# model has to read and can be misled by, and an answer with three solid sources
# beats one with twelve speculative ones.
TOP_K = 6
# Cosine similarity below this is treated as "nothing relevant". A neighbour at 0.2
# shares vocabulary with the question without sharing its answer, and passing it to a
# model invites a confident reply built from unrelated text.
MIN_VECTOR_SCORE = 0.25
# Below this `ts_rank_cd` nothing is returned, for the same reason.
# Deliberately low. `ts_rank_cd` is not normalised across corpora: a phrase that is the
# only match in a small knowledge base scores around 0.03, so a "sensible looking"
# threshold silently discards every real hit and the agent claims ignorance while
# holding the answer. Recall matters more here because the vector path and the LLM
# (which is told not to invent) provide the precision side.
MIN_RANK = 0.01

# Words carrying no retrieval signal. `websearch_to_tsquery` keeps them, and because the
# query is OR-joined a stop word like "the" would otherwise match every chunk and drag
# the ranking toward unrelated documents.
# Words carrying no retrieval signal. `websearch_to_tsquery` keeps them, and because
# the query is OR-joined a stop word like "the" would otherwise match every chunk
# and drag the ranking toward unrelated documents.
_STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "then",
        "than",
        "that",
        "this",
        "these",
        "those",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "do",
        "does",
        "did",
        "doing",
        "have",
        "has",
        "had",
        "having",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "he",
        "she",
        "it",
        "they",
        "them",
        "what",
        "which",
        "who",
        "whom",
        "whose",
        "when",
        "where",
        "why",
        "how",
        "all",
        "any",
        "both",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "too",
        "very",
        "can",
        "will",
        "just",
        "should",
        "now",
        "would",
        "could",
        "about",
        "from",
        "into",
        "over",
        "under",
        "after",
        "before",
        "again",
        "once",
        "here",
        "there",
        "to",
    ]
)

# Chars of excerpt kept per hit.
SNIPPET_RADIUS = 900
# Candidates pulled from the index before filtering, so a single strong match
# buried at position 30 is not lost to the cut.
VECTOR_CANDIDATES = 40


@dataclass(frozen=True)
class Passage:
    """One retrieved chunk, with enough provenance to cite it.

    `source` is `"vector"` or `"lexical"` and travels with the passage so a trace
    reviewer can tell whether an answer came from meaning or from shared keywords.
    """

    chunk_id: str
    document_id: str
    title: str
    ordinal: int
    content: str
    score: float
    source: str


async def search(
    session: AsyncSession,
    query: str,
    *,
    tenant_id: str,
    embeddings: EmbeddingClient | None = None,
    vectors: VectorStore | None = None,
    limit: int = TOP_K,
) -> list[Passage]:
    """Rank this tenant's chunks against a query.

    The tenant is an explicit filter *and* enforced by RLS. The filter keeps the plan
    index-friendly and means the row-level policy is not the only thing standing
    between two tenants; RLS stays as the backstop.
    """
    vector_passages: list[Passage] = []
    if embeddings is not None and vectors is not None:
        try:
            vector_passages = await _vector_search(
                session, query, tenant_id=tenant_id,
                embeddings=embeddings, vectors=vectors, limit=limit,
            )
        except Exception as exc:
            # Logged and fallen through. A vector failure must not break the turn.
            logger.warning("vector_search_unavailable", detail=str(exc))

    lexical_passages = await _lexical_search(session, query, tenant_id=tenant_id, limit=limit)

    # Hybrid merge: prioritize vector passages, merge with lexical, deduplicate by chunk_id
    seen_chunks: set[str] = set()
    combined: list[Passage] = []
    for p in vector_passages:
        if p.chunk_id not in seen_chunks:
            seen_chunks.add(p.chunk_id)
            combined.append(p)
    for p in lexical_passages:
        if p.chunk_id not in seen_chunks:
            seen_chunks.add(p.chunk_id)
            combined.append(p)

    return combined[:limit]


async def _vector_search(
    session: AsyncSession,
    query: str,
    *,
    tenant_id: str,
    embeddings: EmbeddingClient,
    vectors: VectorStore,
    limit: int,
) -> list[Passage]:
    embedded = await embeddings.embed([query], input_type="query")
    hits = await vectors.query(
        embedded[0].vector, tenant_id, top_k=VECTOR_CANDIDATES
    )
    strong = [hit for hit in hits if hit.score >= MIN_VECTOR_SCORE][:limit]
    if not strong:
        return []
    rows = await _load_chunks(session, tenant_id, [hit.chunk_id for hit in strong])
    by_id = {row.chunk_id: row for row in rows}
    passages: list[Passage] = []
    for hit in strong:
        row = by_id.get(hit.chunk_id)
        # A vector whose chunk is gone from Postgres is stale, not an error. Skipping
        # it is correct: the chunk is the source of truth and it no longer exists.
        if row is None:
            continue
        passages.append(
            Passage(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                title=row.title,
                ordinal=row.ordinal,
                content=row.content,
                score=hit.score,
                source="vector",
            )
        )
    return passages


async def _lexical_search(
    session: AsyncSession, query: str, *, tenant_id: str, limit: int
) -> list[Passage]:
    """Postgres full-text search. Always available: no network, no extra service.

    The query is OR-joined rather than handed to `websearch_to_tsquery` whole. That
    function ANDs every token, so a real customer question ("how much notice do i need
    to cancel") matches nothing unless the chunk happens to contain all six words, and
    the agent answers "I don't have that information" while holding the answer. OR-ing
    the meaningful terms is what makes plain-language search work at all.
    """
    tsquery = _or_tsquery(query)
    if tsquery is None:
        # Nothing searchable in the question (all stop words or punctuation). Returning
        # no rows is correct; passing an empty tsquery to Postgres would match nothing
        # anyway, but it would also make `websearch_to_tsquery` raise on some inputs.
        return []

    result = await session.execute(
        text(
            """
            SELECT c.id AS chunk_id, c.document_id, d.title, c.ordinal,
                   left(c.content, :radius) AS excerpt,
                   ts_rank_cd(c.search_vector, to_tsquery('simple', :q)) AS rank
            FROM knowledge_chunk c
            JOIN knowledge_document d ON d.id = c.document_id
            WHERE c.tenant_id = CAST(:tenant AS uuid)
              AND d.status = 'active'
              AND c.search_vector @@ to_tsquery('simple', :q)
            ORDER BY rank DESC, c.ordinal ASC
            LIMIT :lim
            """
        ),
        {"q": tsquery, "tenant": tenant_id, "lim": limit, "radius": SNIPPET_RADIUS},
    )
    return [
        Passage(
            chunk_id=str(row.chunk_id),
            document_id=str(row.document_id),
            title=row.title,
            ordinal=row.ordinal,
            content=row.excerpt,
            score=float(row.rank),
            source="lexical",
        )
        for row in result
        if float(row.rank) >= MIN_RANK
    ]


def _or_tsquery(query: str) -> str | None:
    """Turn a question into an OR-joined tsquery over its meaningful words.

    `simple` config on both sides, matching how `search_vector` is indexed, so the
    comparison is apples to apples. Tokens are stripped of punctuation and single
    characters are dropped: a one-letter token never carries meaning and widens the
    match without ranking anything usefully.
    """
    tokens = re.findall(r"[\w']+", query.lower())
    words = [
        token
        for token in tokens
        if len(token) > 1 and token not in _STOP_WORDS and not token.isdigit()
    ]
    if not words:
        return None
    # Deduplicated so a repeated word cannot inflate rank by appearing twice.
    return " | ".join(dict.fromkeys(words))


@dataclass(frozen=True)
class _ChunkRow:
    chunk_id: str
    document_id: str
    title: str
    ordinal: int
    content: str


async def _load_chunks(
    session: AsyncSession, tenant_id: str, chunk_ids: list[str]
) -> list[_ChunkRow]:
    """Join vector hits back to their chunks, in Postgres, under RLS.

    Done with an ORM select rather than `= ANY(:ids)` because the ids come from an
    external service: they are joined into the query as bound parameters, never
    formatted into SQL.
    """
    from app.models.knowledge import KnowledgeChunk, KnowledgeDocument

    result = await session.execute(
        select(KnowledgeChunk, KnowledgeDocument.title)
        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
        .where(
            KnowledgeChunk.id.in_([uuid.UUID(cid) for cid in chunk_ids]),
            KnowledgeChunk.tenant_id == uuid.UUID(tenant_id),
            KnowledgeDocument.status == "active",
        )
    )
    return [
        _ChunkRow(
            chunk_id=str(chunk.id),
            document_id=str(chunk.document_id),
            title=title,
            ordinal=chunk.ordinal,
            content=chunk.content,
        )
        for chunk, title in result.all()
    ]


def as_context(passages: list[Passage]) -> str:
    """Render passages for the prompt, with their source labelled.

    Numbered and attributed so the model can cite, and so a reviewer reading the
    trace can tell which source a claim came from. Unlabelled context produces
    confident statements with no way to check them later.
    """
    if not passages:
        return ""
    blocks = [
        f"[{index}] {passage.title} (chunk {passage.ordinal})\n{passage.content}"
        for index, passage in enumerate(passages, start=1)
    ]
    return "\n\n".join(blocks)

