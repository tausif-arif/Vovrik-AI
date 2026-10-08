"""Base embedding types and interfaces."""

from __future__ import annotations

from typing import Protocol, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Embedded:
    """One vector with model metadata."""
    vector: list[float]
    model: str
    tokens: int


class BaseEmbeddingClient(Protocol):
    async def embed_passage(self, text: str) -> Embedded:
        ...

    async def embed_query(self, text: str) -> Embedded:
        ...

    async def embed_batch(self, texts: Sequence[str], *, input_type: str) -> list[Embedded]:
        ...
