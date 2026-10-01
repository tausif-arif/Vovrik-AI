"""Getting a tenant's content into the database.

Split into two halves on purpose:

- `chunk_text` is pure and has no database access, so chunking can be reasoned about
  and changed without a migration or a running app.
- `ingest_document` does the writing, and it is idempotent on `checksum`. Re-running
  an import must not create a second copy of the same document, because duplicated
  content retrieves twice and makes the model look like it is contradicting itself.

Chunking splits on sentence boundaries with a size budget, not on fixed offsets.
Splitting mid-sentence produces chunks that each read as broken, and a broken chunk
is worse than no chunk because it retrieves and then reads as nonsense.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument

# Chunks are sized for retrieval, not for a context window: small enough that a quote
# stays quotable, large enough to carry a complete answer.
TARGET_CHUNK_CHARS = 900
MAX_CHUNK_CHARS = 1400

# Sentence ends, including the common abbreviations where a period is not a break.
# "Dr. Smith" must not become two chunks.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
_ABBREVIATIONS = re.compile(
    r"\b(?:mr|mrs|ms|dr|prof|sr|jr|st|vs|etc|e\.g|i\.e|approx|no)\.$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    content: str


def chunk_text(text: str) -> list[Chunk]:
    """Split text into retrieval-sized chunks on sentence boundaries.

    Paragraph breaks are respected first: a heading followed by its text is one
    chunk, and a heading alone is not useful to retrieve.
    """
    normalised = text.replace("\r\n", "\n").strip()
    if not normalised:
        return []

    chunks: list[Chunk] = []
    current = ""
    for paragraph in normalised.split("\n\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        for sentence in _sentences(paragraph):
            candidate = f"{current} {sentence}".strip() if current else sentence
            if len(candidate) <= MAX_CHUNK_CHARS:
                current = candidate
                continue
            # This sentence overflows the budget: flush what we have, then decide
            # whether the sentence has to be cut on its own.
            if current:
                chunks.append(Chunk(len(chunks), current))
                current = ""
            if len(sentence) <= MAX_CHUNK_CHARS:
                current = sentence
            else:
                chunks.extend(_hard_split(sentence, len(chunks)))
                current = ""
        # Paragraph ends are a natural boundary: flush so a chunk never spans two
        # unrelated sections.
        if current:
            chunks.append(Chunk(len(chunks), current))
            current = ""

    if current:
        chunks.append(Chunk(len(chunks), current))
    return _merge_runts(chunks)


def _sentences(paragraph: str) -> list[str]:
    """Split a paragraph into sentences, keeping abbreviations intact."""
    parts = _SENTENCE_END.split(paragraph)
    sentences: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # Re-join when the break landed after an abbreviation: "Dr." + "Smith" is
        # one sentence, and the regex cannot tell.
        if sentences and _ABBREVIATIONS.search(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {part}"
            continue
        sentences.append(part)
    return sentences


def _hard_split(sentence: str, start_ordinal: int) -> list[Chunk]:
    """Cut a single oversized sentence on word boundaries."""
    pieces: list[Chunk] = []
    remaining = sentence
    while len(remaining) > MAX_CHUNK_CHARS:
        cut = remaining.rfind(" ", 0, MAX_CHUNK_CHARS)
        if cut <= 0:
            cut = MAX_CHUNK_CHARS
        pieces.append(Chunk(start_ordinal + len(pieces), remaining[:cut].strip()))
        remaining = remaining[cut:].strip()
    if remaining:
        pieces.append(Chunk(start_ordinal + len(pieces), remaining))
    return pieces


def _merge_runts(chunks: list[Chunk]) -> list[Chunk]:
    """Fold a too-small trailing chunk into the one before it.

    A chunk of four words retrieves easily and answers nothing, and a page of those
    wastes the context budget.
    """
    if len(chunks) < 2:
        return chunks
    if len(chunks[-1].content) >= TARGET_CHUNK_CHARS // 4:
        return chunks
    merged = chunks[-2].content + " " + chunks[-1].content
    if len(merged) <= MAX_CHUNK_CHARS:
        return [*chunks[:-2], Chunk(chunks[-2].ordinal, merged)]
    return chunks


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


async def ingest_document(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    title: str,
    text: str,
    *,
    source_type: str = "manual",
    source_ref: str | None = None,
    language: str = "en",
) -> tuple[KnowledgeDocument, bool]:
    """Store a document and its chunks. Returns (document, created).

    `created` is False when the same content was already ingested for this tenant, in
    which case the existing document is returned untouched.
    """
    digest = checksum(text)
    existing = await session.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.tenant_id == tenant_id,
            KnowledgeDocument.checksum == digest,
        )
    )
    found = existing.scalar_one_or_none()
    if found is not None:
        return found, False

    document = KnowledgeDocument(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        title=title[:512],
        source_type=source_type,
        source_ref=source_ref,
        language=language,
        raw_text=text,
        checksum=digest,
        status="active",
    )
    session.add(document)
    await session.flush()

    for chunk in chunk_text(text):
        session.add(
            KnowledgeChunk(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                document_id=document.id,
                ordinal=chunk.ordinal,
                content=chunk.content,
                # Not an embedding: nothing is embedded until the vector provider is
                # wired, and marking it indexed would make the column lie.
                embedding_state="pending",
            )
        )
    await session.flush()
    return document, True


async def index_chunks(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    document: KnowledgeDocument,
    embeddings,
    vectors,
) -> int:
    """Embed a document's chunks and write them to the vector index.

    Postgres stays the source of truth: this only makes chunks *findable*. A failure
    here leaves the chunks stored and lexically searchable, which is why the caller
    treats an indexing failure as a warning rather than a rollback.
    """
    result = await session.execute(
        select(KnowledgeChunk)
        .where(KnowledgeChunk.document_id == document.id)
        .order_by(KnowledgeChunk.ordinal)
    )
    chunks = list(result.scalars())
    if not chunks:
        return 0

    # Old revision's vectors first: the new chunk ids differ even when the text is
    # nearly identical, so deleting by id would leave the previous copy competing.
    await vectors.delete_document(str(tenant_id), str(document.id))

    embedded = await embeddings.embed(
        [chunk.content for chunk in chunks], input_type="passage"
    )
    await vectors.upsert(
        str(tenant_id),
        [
            (
                str(chunk.id),
                item.vector,
                {
                    "chunk_id": str(chunk.id),
                    "document_id": str(document.id),
                    "tenant_id": str(tenant_id),
                    "ordinal": str(chunk.ordinal),
                },
            )
            for chunk, item in zip(chunks, embedded, strict=True)
        ],
    )

    for chunk, item in zip(chunks, embedded, strict=True):
        chunk.embedding_state = "indexed"
        chunk.embedding_version = 1
        chunk.token_count = item.tokens or None
    await session.flush()
    return len(chunks)
