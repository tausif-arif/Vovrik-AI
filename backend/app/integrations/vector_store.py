"""Pinecone vector store.

Namespacing is the whole design here, so it is worth being explicit: every vector
lives under a per-tenant namespace (`tenant_<uuid>`). Pinecone enforces nothing about
tenant boundaries, so a missing `namespace` on a query is the single bug that would
return one customer's content to another. The namespace is therefore built in one
function and never assembled from a caller-supplied string.

Metadata carries the identifiers needed to join back to Postgres. The vector index is
not the source of truth — `knowledge_chunk` is — so a chunk deleted in Postgres is
reconciled by id rather than by trusting the index to be current.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.config import Settings
from app.llm.base import LLMUnavailable

API_VERSION = "2025-04"
DEFAULT_CANDIDATES = 40


@dataclass(frozen=True)
class VectorHit:
    """One neighbour, before it is joined back to a chunk."""

    chunk_id: str
    score: float


@dataclass(frozen=True)
class CatalogHit:
    """One catalog item neighbour returned from Pinecone."""

    item_id: str
    score: float


class VectorStore:
    """Queries and upserts against one Pinecone index."""

    def __init__(
        self,
        api_key: str,
        index_host: str,
        *,
        namespace_prefix: str = "tenant_",
        timeout_seconds: int = 30,
    ) -> None:
        if not api_key or not index_host:
            raise LLMUnavailable("pinecone index is not configured")
        self._host = index_host
        self._prefix = namespace_prefix
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            headers={
                "Api-Key": api_key,
                "Content-Type": "application/json",
                "X-Pinecone-API-Version": API_VERSION,
            },
        )

    def namespace(self, tenant_id: str) -> str:
        """The one place a Pinecone namespace string is built."""
        return f"{self._prefix}{tenant_id}"

    async def query(
        self, vector: list[float], tenant_id: str, *, top_k: int = DEFAULT_CANDIDATES
    ) -> list[VectorHit]:
        """Nearest chunks for this tenant only."""
        response = await self._post(
            "/query",
            {
                "namespace": self.namespace(tenant_id),
                "vector": vector,
                "topK": top_k,
                "includeMetadata": True,
            },
        )
        matches = response.get("matches") or []
        return [
            VectorHit(
                chunk_id=str((match.get("metadata") or {}).get("chunk_id") or ""),
                score=float(match.get("score") or 0.0),
            )
            for match in matches
            if (match.get("metadata") or {}).get("chunk_id")
        ]

    async def upsert(
        self, tenant_id: str, vectors: list[tuple[str, list[float], dict[str, str]]]
    ) -> None:
        """Write vectors, in batches the API accepts.

        `vectors` is (id, vector, metadata) so the id and its metadata cannot drift
        apart at the call site.
        """
        for start in range(0, len(vectors), 100):
            batch = vectors[start : start + 100]
            await self._post(
                "/vectors/upsert",
                {
                    "namespace": self.namespace(tenant_id),
                    "vectors": [
                        {"id": chunk_id, "values": vector, "metadata": metadata}
                        for chunk_id, vector, metadata in batch
                    ],
                },
            )

    async def delete_by_ids(self, tenant_id: str, chunk_ids: list[str]) -> None:
        for start in range(0, len(chunk_ids), 1000):
            batch = chunk_ids[start : start + 1000]
            if not batch:
                continue
            await self._post(
                "/vectors/delete",
                {"namespace": self.namespace(tenant_id), "ids": batch},
            )

    async def query_catalog(
        self,
        vector: list[float],
        tenant_id: str,
        *,
        entity_type: str | None = None,
        top_k: int = DEFAULT_CANDIDATES,
    ) -> list[CatalogHit]:
        """Nearest catalog items for this tenant only."""
        flt: dict = {"kind": {"$eq": "catalog"}}
        if entity_type:
            flt["entity_type"] = {"$eq": entity_type.lower()}
        response = await self._post(
            "/query",
            {
                "namespace": self.namespace(tenant_id),
                "vector": vector,
                "topK": top_k,
                "filter": flt,
                "includeMetadata": True,
            },
        )
        matches = response.get("matches") or []
        return [
            CatalogHit(
                item_id=str((match.get("metadata") or {}).get("item_id") or ""),
                score=float(match.get("score") or 0.0),
            )
            for match in matches
            if (match.get("metadata") or {}).get("item_id")
        ]

    async def delete_catalog_items(self, tenant_id: str, item_ids: list[str]) -> None:
        """Remove catalog item vectors by prefixed id."""
        prefixed = [f"cat:{iid}" for iid in item_ids if iid]
        if not prefixed:
            return
        try:
            await self.delete_by_ids(tenant_id, prefixed)
        except LLMUnavailable as exc:
            if "Namespace not found" not in str(exc):
                raise

    async def delete_document(self, tenant_id: str, document_id: str) -> None:
        """Remove a document's vectors by metadata filter.

        Used when a document is re-ingested: the chunk ids change even when the text
        is similar, so deleting by id would leave the old revision behind to compete
        with the new one.
        """
        try:
            await self._post(
                "/vectors/delete",
                {
                    "namespace": self.namespace(tenant_id),
                    "filter": {"document_id": {"$eq": document_id}},
                },
            )
        except LLMUnavailable as exc:
            # A tenant's namespace does not exist until their first document is
            # written, so deleting from an empty tenant 404s with
            # "Namespace not found". Nothing to delete is the correct outcome, and
            # treating it as an error would break every first ingest.
            if "Namespace not found" not in str(exc):
                raise

    async def count(self, tenant_id: str) -> int:
        stats = await self._post("/describe_index_stats", {})
        namespaces = stats.get("namespaces") or {}
        entry = namespaces.get(self.namespace(tenant_id)) or {}
        return int(entry.get("vectorCount") or 0)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _post(self, path: str, body: dict) -> dict:
        try:
            response = await self._client.post(f"https://{self._host}{path}", json=body)
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"pinecone transport error: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise LLMUnavailable(
                f"pinecone {path} failed ({response.status_code}): {response.text[:300]}"
            )
        return response.json()


async def build_vector_store(settings: Settings) -> VectorStore:
    """Build the store, resolving the index host from the control plane.

    The host is looked up rather than configured because it encodes the project id and
    the index name; hard-coding it would break the moment an environment used a
    different project.
    """
    api_key = settings.pinecone_api_key
    if not api_key:
        raise LLMUnavailable("pinecone api key is not configured")

    async with httpx.AsyncClient(timeout=20.0, headers={"Api-Key": api_key}) as client:
        response = await client.get("https://api.pinecone.io/indexes")
        response.raise_for_status()
        indexes = response.json().get("indexes") or []

    for index in indexes:
        if index.get("name") == settings.pinecone_index_name:
            host = index.get("host")
            if not host:
                raise LLMUnavailable(
                    f"pinecone index {settings.pinecone_index_name} has no host"
                )
            return VectorStore(
                api_key,
                host,
                namespace_prefix=settings.pinecone_namespace_prefix,
            )
    raise LLMUnavailable(f"pinecone index {settings.pinecone_index_name} not found")
