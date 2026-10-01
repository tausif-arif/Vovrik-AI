"""Embeddings through Pinecone's hosted inference.

Two things about this endpoint that cost time to find, both now encoded here:

1. **`X-Pinecone-API-Version` is required.** Without it Pinecone answers `404` on
   `/embed` and `/models`, which reads exactly like "your plan has no embeddings" —
   the endpoint looks unavailable rather than version-gated. Verified working on
   `2025-04`.
2. **`input_type` is not cosmetic.** The same model produces different vectors for a
   search query and for a document passage, because each is trained with the other as
   the target. Sending a passage as a query, or the reverse, degrades recall quietly:
   results still come back, just worse ones, and nothing errors.

The index is 1024 dimensions, which is what `llama-text-embed-v2` returns.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import httpx

from app.config import Settings
from app.llm.base import LLMUnavailable

EMBED_URL = "https://api.pinecone.io/embed"
API_VERSION = "2025-04"
# Pinecone caps a batch request; larger inputs are split across calls rather than
# rejected. 96 comfortably fits the per-request token budget for this model.
BATCH_SIZE = 96
# Hosted inference bills per token, so a document over this is a warning sign that
# chunking has gone wrong upstream rather than something to silently pay for.
MAX_INPUT_CHARS = 8000


@dataclass(frozen=True)
class Embedded:
    """One vector, with the model that produced it.

    The model is kept on the row because re-embedding with a different model makes
    old vectors incomparable, and a mixed index returns confidently wrong neighbours.
    """

    vector: list[float]
    model: str
    tokens: int


class EmbeddingClient:
    """Hosted embedding client. Stateless apart from the connection pool."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str,
        timeout_seconds: int = 30,
    ) -> None:
        if not api_key:
            raise LLMUnavailable("pinecone api key is not configured")
        self._model = model
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            headers={
                "Api-Key": api_key,
                "Content-Type": "application/json",
                "X-Pinecone-API-Version": API_VERSION,
            },
        )

    async def embed(
        self, texts: Sequence[str], *, input_type: str
    ) -> list[Embedded]:
        """Embed a batch. `input_type` is `"query"` or `"passage"`.

        Raises `LLMUnavailable` on any failure rather than returning fewer vectors:
        a caller that silently received a short list would index documents against
        the wrong chunk ids.
        """
        if not texts:
            return []
        oversized = [t for t in texts if len(t) > MAX_INPUT_CHARS]
        if oversized:
            raise LLMUnavailable(
                f"input of {max(len(t) for t in oversized)} chars exceeds the "
                f"{MAX_INPUT_CHARS} limit; chunk upstream"
            )

        results: list[Embedded] = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            try:
                response = await self._client.post(
                    EMBED_URL,
                    json={
                        "model": self._model,
                        "inputs": [{"text": text} for text in batch],
                        "parameters": {"input_type": input_type, "truncate": "END"},
                    },
                )
            except httpx.HTTPError as exc:
                raise LLMUnavailable(f"embedding transport error: {type(exc).__name__}") from exc

            if response.status_code >= 400:
                raise LLMUnavailable(
                    f"pinecone embedding failed ({response.status_code}): {response.text[:300]}"
                )

            data = response.json().get("data") or []
            if len(data) != len(batch):
                raise LLMUnavailable(
                    f"pinecone returned {len(data)} vectors for {len(batch)} inputs"
                )
            for item in data:
                usage = item.get("usage") or {}
                results.append(
                    Embedded(
                        vector=list(item["values"]),
                        model=self._model,
                        tokens=int(usage.get("total_tokens") or 0),
                    )
                )
        return results

    async def aclose(self) -> None:
        await self._client.aclose()


def build_embedding_client(settings: Settings) -> EmbeddingClient:
    return EmbeddingClient(
        settings.pinecone_api_key or "",
        model=settings.pinecone_embed_model,
    )
