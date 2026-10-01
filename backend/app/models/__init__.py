"""All ORM models.

Importing this package registers every table on `Base.metadata`, which is what
Alembic autogenerate and `Base.metadata.create_all` rely on.
"""

from app.models.audit import AuditLog
from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.models.config_tables import DomainProfile, PromptVersion, VectorIndexState, VerticalPack
from app.models.conversation import Conversation, Message
from app.models.evals import EvalCase, EvalResult, EvalRun
from app.models.identity import Membership, PasswordResetRequest, User
from app.models.ingestion import IngestionJob, IngestionRow
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.outcomes import Feedback, Lead, LeadEvent
from app.models.tenant import ApiKey, RefreshToken, Tenant, TenantDomain
from app.models.tracing import ContentGap, ToolCall, Trace, UsageRecord

__all__ = [
    "ApiKey",
    "AuditLog",
    "CatalogItem",
    "CatalogItemTag",
    "ContentGap",
    "Conversation",
    "DomainProfile",
    "EvalCase",
    "EvalResult",
    "EvalRun",
    "Feedback",
    "IngestionJob",
    "IngestionRow",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "Lead",
    "LeadEvent",
    "Membership",
    "Message",
    "PasswordResetRequest",
    "PromptVersion",
    "RefreshToken",
    "Tag",
    "Tenant",
    "TenantDomain",
    "ToolCall",
    "Trace",
    "UsageRecord",
    "User",
    "VectorIndexState",
    "VerticalPack",
]
