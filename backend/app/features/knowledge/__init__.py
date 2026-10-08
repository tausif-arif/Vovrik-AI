"""Knowledge feature module.

Encapsulates knowledge documents, text chunking, and vector indexing.
"""

from app.features.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.features.knowledge.repository import KnowledgeRepository
from app.features.knowledge.routes import router
from app.features.knowledge.schemas import (
    ChunkResponse,
    CrawlRequest,
    CrawlResponse,
    DocumentCreateRequest,
    DocumentResponse,
    IngestResultResponse,
)
from app.features.knowledge.service import KnowledgeService

__all__ = [
    "ChunkResponse",
    "CrawlRequest",
    "CrawlResponse",
    "DocumentCreateRequest",
    "DocumentResponse",
    "IngestResultResponse",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "KnowledgeRepository",
    "KnowledgeService",
    "router",
]
