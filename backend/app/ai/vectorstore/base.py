"""Base vector store interfaces."""

from __future__ import annotations

from typing import Protocol, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class VectorHit:
    chunk_id: str
    score: float


class BaseVectorStore(Protocol):
    def namespace(self, tenant_id: str) -> str:
        ...

    async def query(self, tenant_id: str, vector: list[float], *, top_k: int) -> list[VectorHit]:
        ...

    async def upsert(self, tenant_id: str, records: Sequence[tuple[str, list[float], dict[str, object]]]) -> None:
        ...

    async def delete(self, tenant_id: str, chunk_ids: Sequence[str]) -> None:
        ...
