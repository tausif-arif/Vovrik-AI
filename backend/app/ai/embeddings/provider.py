"""Hosted embedding provider client implementation."""

from __future__ import annotations

from app.integrations.embeddings import (
    Embedded,
    EmbeddingClient,
    build_embedding_client,
)

__all__ = ["Embedded", "EmbeddingClient", "build_embedding_client"]
