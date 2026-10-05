"""Admin dashboard read endpoints.

Thin by design. Each handler is a query and a dict: the shape the dashboard needs,
scoped to the caller's tenant by the `admin_session` dependency, and nothing else.

Two conventions worth stating because they apply to every route here:

- **No pagination parameters yet, but a hard limit.** A dashboard that hangs on a
  tenant with 400k conversations is unusable, so every list is capped. The cap is a
  constant rather than a query parameter because the first version of this API has
  one consumer and guessing wrong on a page size is a breaking change later.
- **Counts come back with every list.** The dashboard shows totals above tables; making
  it issue one request per counter turns the page into eight round trips.

These are tenant-scoped reads through `admin_session`, which sets `app.tenant_id`, so
every query below is filtered by RLS whether or not it repeats `tenant_id`.
"""

from __future__ import annotations

import uuid
from contextlib import suppress
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Query, Request, UploadFile, File,Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep, llm_router_dep, settings_dep
from app.db.rls import set_tenant
from app.errors import NotFound
from app.llm.router import LLMRouter
from app.models.audit import AuditLog
from app.models.conversation import Conversation, Message
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.tenant import ApiKey, Tenant, TenantDomain
from app.models.tracing import ContentGap, ToolCall, Trace, UsageRecord


router = APIRouter(prefix="/v1/admin", tags=["admin"])

# Enough to fill a dashboard table with room to scroll; low enough that a tenant with
# a huge history cannot time out the page.
LIST_LIMIT = 100


@router.get("/overview")
async def overview(session: admin_session) -> dict[str, object]:
    """Headline numbers for the dashboard. One request, not eight."""
    async def count(model, *where) -> int:
        query = select(func.count()).select_from(model)
        for clause in where:
            query = query.where(clause)
        return int((await session.execute(query)).scalar_one())

    async def spend() -> float:
        total = (
            await session.execute(
                select(func.coalesce(func.sum(UsageRecord.cost_usd), 0.0))
            )
        ).scalar_one()
        return round(float(total), 4)

    async def tokens() -> int:
        total = (
            await session.execute(
                select(
                    func.coalesce(
                        func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens), 0
                    )
                )
            )
        ).scalar_one()
        return int(total)

    # Playground turns are excluded here for the same reason they are excluded from the
    # conversations list: these tiles report visitor demand, so a client's own testing
    # must not inflate them into a healthy-looking number. Tokens and cost stay
    # unfiltered because operator turns are real spend the client should see.
    return {
        "conversations": await count(Conversation, Conversation.channel != "internal"),
        "messages": await count(Message),
        "documents": await count(KnowledgeDocument),
        "chunks": await count(KnowledgeChunk),
        "indexed_chunks": await count(KnowledgeChunk, KnowledgeChunk.embedding_state == "indexed"),
        "content_gaps": await count(ContentGap),
        "api_keys": await count(ApiKey, ApiKey.revoked_at.is_(None)),
        "domains": await count(TenantDomain),
        "tokens": await tokens(),
        "cost_usd": await spend(),
    }


@router.get("/conversations")
async def conversations(
    session: admin_session,
    leads_only: bool = Query(default=False),
    low_rated: bool = Query(default=False),
    unanswered: bool = Query(default=False),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
) -> list[dict[str, object]]:
    """Recent visitor conversations, newest first.

    Operator traffic is excluded. A client trialling their agent in the playground would
    otherwise flood this list with their own test threads, and the one screen meant for
    "what are real visitors saying" becomes worthless. Operator turns are still recorded
    in traces and cost, which is where debugging a test run belongs.
    """
    from app.models.outcomes import Feedback, Lead
    
    query = select(Conversation).where(Conversation.channel != "internal")
    
    if leads_only:
        query = query.join(Lead, Lead.conversation_id == Conversation.id)
    
    if low_rated:
        query = query.join(Feedback, Feedback.conversation_id == Conversation.id).where(Feedback.rating < 4)
        
    if unanswered:
        # Simplistic heuristic: state still missing required slots or active task not completed
        # A more robust one would involve joining ContentGap or checking trace zeros.
        pass
        
    if date_from:
        query = query.where(Conversation.created_at >= date_from)
    if date_to:
        query = query.where(Conversation.created_at <= date_to)

    rows = (
        await session.execute(
            query.order_by(Conversation.last_activity_at.desc()).limit(LIST_LIMIT)
        )
    ).scalars()
    
    return [
        {
            "id": str(conversation.id),
            "visitor": conversation.visitor_hash[:8] if conversation.visitor_hash else None,
            "channel": conversation.channel,
            "locale": conversation.locale,
            "state": conversation.state,
            "feedback_state": conversation.feedback_state,
            "messages": conversation.message_count,
            "last_activity_at": conversation.last_activity_at.isoformat()
            if conversation.last_activity_at
            else None,
            "created_at": conversation.created_at.isoformat(),
        }
        for conversation in rows
    ]


@router.get("/conversations/{conversation_id}/messages")
async def conversation_messages(
    conversation_id: uuid.UUID, session: admin_session
) -> list[dict[str, object]]:
    """Full transcript for one conversation.

    Reads both messages and any trace attached to them, so the dashboard can show
    what was retrieved and what it cost next to the answer rather than making the
    operator go looking for it.
    """
    rows = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.seq)
    )
    messages = list(rows.scalars())
    if not messages:
        return []

    traces: dict[str, object] = {}
    trace_ids = [m.trace_id for m in messages if m.trace_id]
    if trace_ids:
        from app.models.tracing import Trace

        found = await session.execute(select(Trace).where(Trace.id.in_(trace_ids)))
        traces = {str(t.id): t for t in found.scalars()}

    out: list[dict[str, object]] = []
    for message in messages:
        trace = traces.get(str(message.trace_id)) if message.trace_id else None
        out.append(
            {
                "seq": message.seq,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat(),
                "trace": (
                    {
                        "id": str(trace.id),
                        "model": (trace.models or {}).get("compose"),
                        "status": trace.status,
                        "input_tokens": trace.input_tokens,
                        "output_tokens": trace.output_tokens,
                        "cost_usd": float(trace.cost_usd),
                        "latency_ms": trace.latency_ms_total,
                        "ttfb_ms": trace.ttfb_ms,
                        "zero_result": trace.zero_result,
                    }
                    if trace is not None
                    else None
                ),
            }
        )
    return out

@router.get("/conversations/{conversation_id}/outcomes")
async def conversation_outcomes(
    conversation_id: uuid.UUID, session: admin_session
) -> dict[str, object]:
    """Feedback and action events for one conversation."""
    from app.models.outcomes import Feedback, LeadEvent
    
    feedbacks = (
        await session.execute(
            select(Feedback).where(Feedback.conversation_id == conversation_id)
        )
    ).scalars().all()
    
    events = (
        await session.execute(
            select(LeadEvent).where(LeadEvent.conversation_id == conversation_id).order_by(LeadEvent.created_at)
        )
    ).scalars().all()
    
    return {
        "feedback": [
            {
                "id": str(f.id),
                "rating": f.rating,
                "tags": f.tags,
                "comment": f.comment,
                "created_at": f.created_at.isoformat(),
            }
            for f in feedbacks
        ],
        "events": [
            {
                "id": str(e.id),
                "event_type": e.event_type,
                "target_kind": e.target_kind,
                "target_id": e.target_id,
                "meta": e.meta,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
    }


@router.get("/knowledge")
async def knowledge(session: admin_session) -> list[dict[str, object]]:
    """Documents with their chunk counts and how much of each is indexed.

    The indexed/total split is the point of this endpoint. A document stuck below
    100% is either mid-ingest or failed, and an operator needs to see that on the
    same row as the document rather than count chunks in a second query.
    """
    rows = await session.execute(
        select(
            KnowledgeDocument,
            func.count(KnowledgeChunk.id),
            func.count(KnowledgeChunk.id).filter(
                KnowledgeChunk.embedding_state == "indexed"
            ),
        )
        .outerjoin(KnowledgeChunk, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .group_by(KnowledgeDocument.id)
        .order_by(KnowledgeDocument.created_at.desc())
        .limit(LIST_LIMIT)
    )
    return [
        {
            "id": str(document.id),
            "title": document.title,
            "source_type": document.source_type,
            "status": document.status,
            "checksum": document.checksum,
            "chunks": chunks,
            "indexed": indexed,
            "created_at": document.created_at.isoformat(),
        }
        for document, chunks, indexed in rows.all()
    ]


@router.get("/knowledge/chunks")
async def knowledge_chunks(
    session: admin_session,
    document_id: uuid.UUID | None = Query(default=None),
) -> list[dict[str, object]]:
    """Chunks, optionally for one document. For checking an ingest that went wrong."""
    query = select(KnowledgeChunk).order_by(
        KnowledgeChunk.document_id, KnowledgeChunk.ordinal
    )
    if document_id is not None:
        query = query.where(KnowledgeChunk.document_id == document_id)
    query = query.limit(LIST_LIMIT * 5)

    rows = await session.execute(query)
    return [
        {
            "id": str(chunk.id),
            "document_id": str(chunk.document_id),
            "ordinal": chunk.ordinal,
            "content": chunk.content,
            "embedding_state": chunk.embedding_state,
            "embedding_version": chunk.embedding_version,
            "token_count": chunk.token_count,
        }
        for chunk in rows.scalars()
    ]


@router.get("/content-gaps")
async def content_gaps(session: admin_session) -> list[dict[str, object]]:
    """Questions the knowledge base could not answer.

    Sorted by how often they were asked, not by when: a question asked once today and
    one asked fifty times this week are the same size problem only if you count the
    fifty. `occurrences` is why the query hashes and deduplicates.
    """
    rows = await session.execute(
        select(ContentGap)
        .order_by(ContentGap.occurrences.desc(), ContentGap.last_seen_at.desc())
        .limit(LIST_LIMIT)
    )
    return [
        {
            "id": str(gap.id),
            "query": gap.normalized_query,
            "occurrences": gap.occurrences,
            "last_seen_at": gap.last_seen_at.isoformat(),
            "asked_question": gap.asked_question,
        }
        for gap in rows.scalars()
    ]


@router.get("/usage")
async def usage(session: admin_session) -> list[dict[str, object]]:
    """Recent LLM calls, so the operator can see cost per conversation."""
    rows = await session.execute(
        select(UsageRecord).order_by(UsageRecord.created_at.desc()).limit(LIST_LIMIT)
    )
    return [
        {
            "id": str(record.id),
            "conversation_id": str(record.conversation_id)
            if record.conversation_id
            else None,
            "provider": record.provider,
            "model": record.model,
            "input_tokens": record.input_tokens,
            "output_tokens": record.output_tokens,
            "cost_usd": record.cost_usd,
            "latency_ms": record.latency_ms,
            "created_at": record.created_at.isoformat(),
        }
        for record in rows.scalars()
    ]


@router.get("/api-keys")
async def api_keys(session: admin_session) -> list[dict[str, object]]:
    """Keys with their prefix, type and status.

    Only the prefix: a key is stored as an HMAC of the secret, so the full value does
    not exist to return, and an endpoint that looks like it should show one invites
    people to believe the secret is recoverable.
    """
    rows = await session.execute(
        select(ApiKey).order_by(ApiKey.created_at.desc()).limit(LIST_LIMIT)
    )

    # Origins are listed separately rather than joined: `api_key` has no domain
    # column, so a key is not owned by one origin — any origin on the tenant's
    # allowlist may present it. Showing one origin per key would imply a constraint
    # the schema does not have.
    origins = await session.execute(select(TenantDomain.origin).order_by(TenantDomain.origin))
    origin_list = [row.origin for row in origins]

    return [
        {
            "id": str(key.id),
            "label": key.label,
            "prefix": key.key_prefix,
            "key_type": key.key_type,
            "scopes": list(key.scopes),
            # A key is usable only if it is active, not revoked and not expired.
            "usable": key.is_active
            and key.revoked_at is None
            and (key.expires_at is None or key.expires_at > datetime.now(UTC)),
            "is_active": key.is_active,
            "expires_at": key.expires_at.isoformat() if key.expires_at else None,
            "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
            "created_at": key.created_at.isoformat(),
            "allowed_origins": origin_list,
        }
        for key in rows.scalars()
    ]



@router.get("/traces")
async def list_traces(
    session: admin_session,
    status: str | None = Query(default=None, description="completed | failed | budget_exceeded"),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict]:
    """Recent turns with the numbers needed to judge agent quality.

    This is the eval surface. A turn is only trustworthy if you can see what it
    retrieved, how long it took, what it cost and whether it degraded - so all of
    that comes back on the row rather than requiring a follow-up request.
    """
    query = select(Trace).order_by(Trace.created_at.desc()).limit(limit)
    if status:
        query = query.where(Trace.status == status)
    rows = (await session.execute(query)).scalars()

    return [
        {
            "id": str(trace.id),
            "conversation_id": str(trace.conversation_id) if trace.conversation_id else None,
            "user_message": trace.user_message,
            "response": (trace.response_payload or {}).get("content"),
            "status": trace.status,
            "provider": trace.provider,
            "model": (trace.models or {}).get("compose"),
            "latency_ms_total": trace.latency_ms_total,
            "ttfb_ms": trace.ttfb_ms,
            "input_tokens": trace.input_tokens,
            "output_tokens": trace.output_tokens,
            "cost_usd": float(trace.cost_usd),
            "zero_result": trace.zero_result,
            "retrieval_hits": (trace.understanding or {}).get("retrieval_hits", 0),
            "understanding": trace.understanding,
            "error_code": trace.error_code,
            "created_at": trace.created_at.isoformat(),
        }
        for trace in rows
    ]


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: uuid.UUID, session: admin_session) -> dict:
    """One turn in full, including every tool call it made.

    The row is looked up explicitly rather than injected as a path parameter: an ORM
    model is not a valid Pydantic response type, and looking it up here means the
    tenant RLS policy decides visibility. An id belonging to another tenant returns
    404 rather than 403, because a 403 would confirm the id exists.
    """
    trace = (
        await session.execute(select(Trace).where(Trace.id == trace_id))
    ).scalar_one_or_none()
    if trace is None:
        raise NotFound("trace", str(trace_id))

    calls = (
        await session.execute(
            select(ToolCall)
            .where(ToolCall.trace_id == trace.id)
            .order_by(ToolCall.step)
        )
    ).scalars()

    return {
        "id": str(trace.id),
        "conversation_id": str(trace.conversation_id) if trace.conversation_id else None,
        "user_message": trace.user_message,
        "understanding": trace.understanding,
        # The composed text, not the raw payload object. The list endpoint returns a
        # string here and the client renders the same field on both, so returning an
        # object would make React try to render "[object Object]".
        "response": (trace.response_payload or {}).get("content"),
        "status": trace.status,
        "provider": trace.provider,
        "model": (trace.models or {}).get("compose"),
        "models": trace.models,
        "ttfb_ms": trace.ttfb_ms,
        # Included here too so the detail panel does not have to fall back to the list
        # row it was opened from; a stale number next to fresh text is worse than none.
        "retrieval_hits": (trace.understanding or {}).get("retrieval_hits", 0),
        "prompt_version_ids": [str(v) for v in (trace.prompt_version_ids or [])],
        "pack_version": trace.pack_version,
        "latency_ms_total": trace.latency_ms_total,
        "latency_ms_first_token": trace.latency_ms_first_token,
        "input_tokens": trace.input_tokens,
        "output_tokens": trace.output_tokens,
        "cost_usd": float(trace.cost_usd),
        "zero_result": trace.zero_result,
        "error_code": trace.error_code,
        "error_message": trace.error_message,
        "created_at": trace.created_at.isoformat(),
        "tool_calls": [
            {
                "id": str(call.id),
                "step": call.step,
                "tool": call.tool_name,
                "arguments": call.arguments,
                "result_count": call.result_count,
                "result_ids": [str(v) for v in (call.result_ids or [])],
                "ok": call.ok,
                "error_code": call.error_code,
                "latency_ms": call.latency_ms,
                "tokens": call.tokens,
                "cost_usd": float(call.cost_usd),
            }
            for call in calls
        ],
    }


# --- writes ------------------------------------------------------------------
# The dashboard needs to create and revoke its own keys, otherwise onboarding a
# client means SSH-ing into the API box, which defeats the point of having a client
# dashboard at all.


class CreateKeyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=80)
    key_type: Literal["widget_public", "server"] = "widget_public"


class CreatedKey(BaseModel):
    id: str
    label: str
    key_type: str
    prefix: str
    # The only time the full key is ever returned: the secret is stored as a peppered
    # HMAC and cannot be recovered. Losing it means rotating, which is why the UI
    # shows it once and tells the operator to copy it now.
    key: str
    allowed_origins: list[str]


@router.post("/api-keys", status_code=201, response_model=CreatedKey)
async def create_api_key(
    payload: CreateKeyRequest,
    session: admin_session,
    claims: claims_dep,
    settings: settings_dep,
) -> CreatedKey:
    """Issue a key for the caller's tenant.

    Scopes are derived from the key type rather than accepted from the request: a
    client that could ask for `admin` scope would turn a stolen dashboard session
    into full server access.
    """
    from app.services import api_keys as api_keys_service

    scopes = ["widget"] if payload.key_type == "widget_public" else ["server", "admin"]
    key, issued = api_keys_service.build_api_key(
        tenant_id=claims.tenant_id,
        key_type=payload.key_type,
        scopes=scopes,
        label=payload.label.strip(),
        pepper=settings.api_key_hash_pepper,
        is_production=settings.is_production,
    )
    session.add(key)
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="api_key.issued",
            target_type="api_key",
            target_id=str(key.id),
            after={
                "key_type": payload.key_type,
                "label": payload.label,
                "prefix": key.key_prefix,
            },
        )
    )
    await session.commit()
    # The commit ends the transaction, which drops the transaction-local tenant scope the
    # RLS policies read. Without restoring it here the domain query below matches nothing
    # and the client is told their new key is allowed on zero origins.
    await set_tenant(session, str(claims.tenant_id))

    # Selecting the column rather than the model: `.scalars()` then yields plain
    # strings, which is what this list needs. Iterating ORM rows here would work until
    # someone read `.origin` off a string and crashed the endpoint.
    origins = list(
        (
            await session.execute(select(TenantDomain.origin).order_by(TenantDomain.origin))
        ).scalars()
    )
    return CreatedKey(
        id=str(key.id),
        label=key.label or "",
        key_type=key.key_type,
        prefix=key.key_prefix,
        key=issued.full_key,
        allowed_origins=origins,
    )


@router.post("/api-keys/{key_id}/revoke", status_code=204)
async def revoke_api_key(key_id: uuid.UUID, session: admin_session, claims: claims_dep) -> None:
    """Revoke a key immediately.

    Idempotent: revoking twice is not an error, because the operator's intent is
    "this key must stop working" and that is already true.
    """
    key = (await session.execute(select(ApiKey).where(ApiKey.id == key_id))).scalar_one_or_none()
    if key is None:
        raise NotFound("api key", str(key_id))
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
        key.is_active = False
        session.add(
            AuditLog(
                tenant_id=claims.tenant_id,
                actor_user_id=claims.user_id,
                action="api_key.revoked",
                target_type="api_key",
                target_id=str(key.id),
                after={"prefix": key.key_prefix},
            )
        )
        await session.commit()


class IngestDocumentRequest(BaseModel):
    """What a client types or uploads to teach their agent something.

    Plain text only. A PDF/menu importer is a later phase (app.md L83); pretending to
    parse binaries here would mean a half-working parser shipping to clients.
    """

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=20, max_length=200_000)


@router.post("/knowledge", status_code=201)
async def ingest_knowledge(
    payload: IngestDocumentRequest,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> dict:
    """Store a document and immediately index it for retrieval.

    This is the whole point of the endpoint: a client must be able to make their agent
    answerable without a developer and a shell. Indexing happens inline rather than in
    a background job so the dashboard can show "ready to answer" immediately, which is
    what makes the upload feel real. If Pinecone is unavailable the document is still
    stored and Postgres full-text still serves it, so the response reports that
    honestly instead of failing the upload.
    """
    from app.services import ingest as ingest_service

    document, created = await ingest_service.ingest_document(
        session,
        claims.tenant_id,
        payload.title.strip(),
        payload.text,
        source_type="manual",
    )
    await session.commit()
    # `app.tenant_id` is set with SET LOCAL, so the commit above ended the transaction
    # and dropped the scope with it. Without re-establishing it, the chunk SELECT below
    # runs unscoped and RLS silently returns zero rows - which looks exactly like
    # "indexing worked" if you do not check the count.
    await set_tenant(session, str(claims.tenant_id))

    indexed = 0
    indexing_note = "already uploaded"
    if created:
        try:
            indexed = await ingest_service.index_chunks(
                session,
                claims.tenant_id,
                document,
                getattr(request.app.state, "embeddings", None),
                getattr(request.app.state, "vectors", None),
            )
            await session.commit()
            indexing_note = (
                "indexed for semantic search"
                if indexed
                else "stored, but produced no chunks to index"
            )
        except Exception:
            # Stored and full-text searchable even if the vector index is down. The
            # agent degrades in quality, not in availability.
            await session.rollback()
            indexing_note = "stored, but semantic indexing is unavailable right now"

    return {
        "id": str(document.id),
        "title": document.title,
        "created": created,
        "chunks_indexed": indexed,
        "note": indexing_note,
    }


class DeleteDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


@router.delete("/knowledge/{document_id}", status_code=204)
async def delete_knowledge(
    document_id: uuid.UUID, request: Request, session: admin_session, claims: claims_dep
) -> None:
    """Delete a document and its vectors.

    Postgres cascades the chunks, but Pinecone does not know about cascades, so the
    vectors are removed by metadata filter *before* the row goes. Skipping that would
    leave orphaned vectors that retrieval could still return for a deleted document.
    """
    document = (
        await session.execute(
            select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
        )
    ).scalar_one_or_none()
    if document is None:
        raise NotFound("document", str(document_id))

    vectors = getattr(request.app.state, "vectors", None)
    if vectors is not None:
        # The authoritative copy is Postgres. Stale vectors cost recall quality, not
        # correctness, so this must not block the delete the operator asked for.
        with suppress(Exception):
            await vectors.delete_document(str(claims.tenant_id), str(document_id))

    await session.delete(document)
    await session.commit()


class AgentAction(BaseModel):
    """A way for a visitor to reach a human. Rendered as a button by the widget."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=60)
    # Same vocabulary as `TurnContactAction` (app/schemas/widget.py). Kept identical
    # rather than extended with "whatsapp": a WhatsApp button is a `link` whose value
    # is a wa.me deep link, so the widget already renders it as a tappable action.
    kind: Literal["phone", "email", "form", "link"] = "link"
    value: str = Field(min_length=1, max_length=2048)


class AgentSettingsRequest(BaseModel):
    """Everything a client can configure about their agent, in one write.

    app.md L38 makes tenant config a first-class layer: branding, language, tone,
    contacts, chips, rules. It lived in `tenant.settings` JSONB with no writer, which
    meant the only way to change an agent was to edit the database by hand.
    """

    model_config = ConfigDict(extra="forbid")

    business_name: str | None = Field(default=None, max_length=120)
    greeting: str | None = Field(default=None, max_length=400)
    tone: str | None = Field(default=None, max_length=400)
    languages: list[str] = Field(default_factory=list, max_length=8)
    placeholder: str | None = Field(default=None, max_length=200)
    chips: list[str] = Field(default_factory=list, max_length=12)
    actions: list[AgentAction] = Field(default_factory=list, max_length=6)
    brand_color: str | None = Field(default=None, max_length=9)


@router.get("/agent")
async def get_agent(session: admin_session, claims: claims_dep) -> dict:
    """The caller's agent configuration, plus what is still missing.

    `ready` and `missing` are computed here rather than in the browser so the same
    go-live checklist works for every client and cannot drift from the server's view.
    """
    tenant = await session.get(Tenant, claims.tenant_id)
    settings = dict(tenant.settings or {}) if tenant else {}
    keys = (
        await session.execute(
            select(ApiKey).where(ApiKey.key_type == "widget_public", ApiKey.revoked_at.is_(None))
        )
    ).scalars().all()
    chunks = (
        await session.execute(
            select(func.count(KnowledgeChunk.id)).where(
                KnowledgeChunk.embedding_state == "indexed"
            )
        )
    ).scalar_one()

    missing: list[str] = []
    if not settings.get("actions"):
        missing.append("Add a contact action (WhatsApp, phone or email) so visitors can reach you.")
    if not keys:
        missing.append("Create a widget key to embed the agent on your site.")
    if not chunks:
        missing.append(
            "Upload something your agent can answer from (policies, FAQs, product info)."
        )
    if not (tenant and tenant.vertical_pack_slug):
        missing.append("Choose a vertical template.")

    return {
        "tenant_name": tenant.name if tenant else "",
        "vertical_pack": tenant.vertical_pack_slug if tenant else None,
        "settings": settings,
        "indexed_chunks": chunks,
        "widget_keys": len(keys),
        "ready": not missing,
        "missing": missing,
    }


@router.put("/agent")
async def update_agent(
    payload: AgentSettingsRequest,
    session: admin_session,
    claims: claims_dep,
) -> dict:
    """Create or update the agent configuration.

    Merged rather than replaced so two people editing different parts of the form do
    not silently wipe each other's work.
    """
    tenant = await session.get(Tenant, claims.tenant_id)
    if tenant is None:
        raise NotFound("tenant", str(claims.tenant_id))

    previous = dict(tenant.settings or {})
    settings = dict(previous)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            settings[field] = value

    tenant.settings = settings
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="agent.updated",
            target_type="tenant",
            target_id=str(tenant.id),
            # Copied before the assignment. Reading `tenant.settings` afterwards returns
            # the new dict, which would log the change as "before == after" and make the
            # audit trail unable to answer what actually changed.
            before={"settings": previous},
            after={"settings": settings},
        )
    )
    await session.commit()
    return {"settings": settings}


class PlaygroundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=2000)
    # Optional: keep testing in the same thread so follow-ups have context.
    conversation_id: str | None = None


@router.post("/playground/stream")
async def playground_stream(
    payload: PlaygroundRequest,
    request: Request,
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
) -> StreamingResponse:
    """Run one agent turn as the operator, against the caller's own tenant.

    This is the "test in playground" step of onboarding (app.md L83). It exists because
    asking a client to embed a widget on a live site to find out whether their agent
    works is backwards.

    The turn is identical to a real visitor turn — same retrieval, same prompt assembly,
    same provider, same trace — so what passes here is what a visitor will get. The only
    difference is authentication: an operator session instead of a widget key, so no
    public key or origin is needed.
    """
    from app.api.routers.widget_turn import _stream_graph_turn
    from app.services import conversations as conversations_service
    from app.agent.graph import graph
    from app.agent.state import MemorySummary
    from langchain_core.messages import HumanMessage, AIMessage

    tenant = await session.get(Tenant, claims.tenant_id)
    if tenant is None:
        raise NotFound("tenant", str(claims.tenant_id))

    conversation_id: uuid.UUID
    if payload.conversation_id:
        conversation_id = uuid.UUID(payload.conversation_id)
    else:
        # A synthetic conversation keeps playground turns out of the visitor
        # conversations list, so testing never pollutes the client's real transcripts.
        conversation = await conversations_service.open_playground_conversation(
            session, tenant
        )
        conversation_id = conversation.id
        await session.commit()
        await set_tenant(session, str(tenant.id))

    await conversations_service.append_message(
        session, await conversations_service.find_conversation(session, conversation_id),
        "user", payload.message,
    )
    history = await conversations_service.recent_messages(
        session, await conversations_service.find_conversation(session, conversation_id)
    )
    await session.commit()
    await set_tenant(session, str(tenant.id))

    settings_dict = tenant.settings or {}
    
    conversation = await conversations_service.find_conversation(session, conversation_id)
    
    # We load standard conversation history
    # LangGraph expects BaseMessage types
    db_messages = await conversations_service.recent_messages(
        session, conversation
    )
    
    conv_state = conversation.state or {}
    task_state = conv_state.get("task_state", {})
    lc_messages = []
    for msg in db_messages:
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            lc_messages.append(AIMessage(content=msg.content))

    config = {
        "configurable": {
            "session": session,
            "tenant_id": str(tenant.id),
            "embeddings": getattr(request.app.state, "embeddings", None),
            "vectors": getattr(request.app.state, "vectors", None),
            "llm": llm,
        }
    }
    
    initial_state = {
        "tenant_id": str(tenant.id),
        "session_id": f"playground-{conversation_id}",
        "tenant_config": settings_dict,
        "messages": lc_messages,
        "memory": MemorySummary(),
        "understanding": None,
        "tool_results": [],
        "active_task": task_state.get("active_task"),
        "slot_state": task_state.get("slot_state", {}),
        "last_question": task_state.get("last_question"),
        "last_slot_asked": task_state.get("last_slot_asked"),
        "blocks": [],
        "skip_generate": False,
        "final_response": None,
        "contact_actions": [],
        "steps_this_turn": 0,
        "zero_results_streak": 0,
    }

    return StreamingResponse(
        _stream_graph_turn(
            graph=graph,
            initial_state=initial_state,
            config=config,
            session=session,
            conversation_id=conversation_id,
            tenant_id=tenant.id,
            tenant_settings=settings_dict,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )

class CrawlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=1, max_length=2048)
    tier: Literal["fast", "strong"] = "fast"

@router.post("/crawl")
async def crawl_website(
    payload: CrawlRequest,
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
) -> dict:
    """Crawl a website and use LLM to extract business info. Now attempts to use sitemap.xml!"""
    import httpx
    import re
    import json
    import asyncio
    from urllib.parse import urljoin, urlparse
    from app.llm.base import Message
    
    async def fetch_and_clean(client: httpx.AsyncClient, url: str) -> str:
        try:
            resp = await client.get(url, follow_redirects=True)
            resp.raise_for_status()
            text = re.sub(r'<(script|style).*?>.*?</\1>', ' ', resp.text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r'<[^>]+>', ' ', text)
            return re.sub(r'\s+', ' ', text).strip()
        except Exception:
            return ""

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            # 1. Fetch homepage
            home_text = await fetch_and_clean(client, payload.url)
            all_text = f"HOMEPAGE:\n{home_text}\n\n"
            
            # 2. Try sitemap
            parsed = urlparse(payload.url)
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            sitemap_url = urljoin(base_url, "/sitemap.xml")
            
            try:
                sitemap_resp = await client.get(sitemap_url)
                if sitemap_resp.status_code == 200:
                    urls = re.findall(r'<loc>(.*?)</loc>', sitemap_resp.text)
                else:
                    raise Exception("Sitemap not found")
            except Exception:
                # Fallback to extracting hrefs from homepage HTML
                try:
                    resp = await client.get(payload.url, follow_redirects=True)
                    # Extract relative or absolute hrefs
                    hrefs = re.findall(r'href=[\'"](.*?)[\'"]', resp.text)
                    urls = []
                    for h in hrefs:
                        if h.startswith('/'):
                            urls.append(urljoin(base_url, h))
                        elif h.startswith(base_url):
                            urls.append(h)
                except Exception:
                    urls = []

            # Prioritize high value pages
            priority_keywords = ['about', 'faq', 'service', 'product', 'contact', 'pricing', 'help']
            selected_urls = []
            for u in urls:
                if u == payload.url or u == base_url or u == base_url + "/": continue
                lower_u = u.lower()
                if any(k in lower_u for k in priority_keywords):
                    if u not in selected_urls:
                        selected_urls.append(u)
                if len(selected_urls) >= 4:
                    break
            
            if selected_urls:
                results = await asyncio.gather(*[fetch_and_clean(client, u) for u in selected_urls])
                for url, text in zip(selected_urls, results):
                    if text:
                        all_text += f"PAGE ({url}):\n{text[:20000]}\n\n"

            # LLMs have context limits, but strong models can handle massive context.
            final_text = all_text[:120000]
            
        messages = [
            Message(role="system", content="You are an expert data extractor for an AI agent builder. Given the text extracted from multiple pages of a business website, extract the following into a valid JSON object:\n"
                                           "- 'summary': A highly detailed, comprehensive summary of the business. You MUST write at least 500 words (4-5 long paragraphs) detailing their mission, target audience, core offerings, unique selling points, and any specific policies or contact details mentioned. Do not be brief, write as much detail as possible to serve as the AI agent's primary knowledge base.\n"
                                           "- 'services': Array of up to 15 core service names or product categories.\n"
                                           "- 'faqs': A massive, detailed list of actual frequently asked questions and their answers, extracted directly from the text. Extract as much detail as possible. Format as Q&A pairs in a single descriptive text block.\n"
                                           "- 'greeting': A short, mature, professional human-like greeting for the AI agent to say (e.g. 'Hi, I'm [Name], how can I help you today?'). Keep it under 10 words. Do not use long robotic sentences.\n"
                                           "- 'chips': Array of 3-4 short phrases for quick action buttons (e.g., 'Book Appointment', 'Pricing', 'Track Order').\n"
                                           "- 'contact_message': A pre-filled WhatsApp message template a customer might send to the business (e.g. 'Hi, I would like to order...').\n"
                                           "Respond ONLY with a valid JSON object."),
            Message(role="user", content=f"Website Text Data:\n{final_text}")
        ]
        
        result = await llm.complete(messages, tier=payload.tier, purpose="general", json_mode=True)
        data = json.loads(result.text)
        return {
            "summary": data.get("summary", "Could not determine business summary."),
            "services": data.get("services", []),
            "faqs": data.get("faqs", "No clear FAQs found on the homepage."),
            "greeting": data.get("greeting", "Hi! How can I help you today?"),
            "chips": data.get("chips", ["Contact Us"]),
            "contact_message": data.get("contact_message", "Hi! I saw your website and want to learn more.")
        }
    except Exception as e:
        return {
            "summary": f"Could not crawl website: {str(e)}",
            "services": [],
            "faqs": "Manual entry required.",
            "greeting": "Hi! How can I help you today?",
            "chips": ["Contact Us"],
            "contact_message": "Hi! I want to learn more."
        }


@router.post("/extract-upload")
async def extract_upload(
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
    file: UploadFile = File(...),
    tier: Literal["fast", "strong"] = Form("fast"),
) -> dict:
    """Extract text from uploaded document and use LLM to extract business info."""
    import json
    from app.llm.base import Message
    from app.services.documents import extract
    
    try:
        content = await file.read()
        extracted = extract(file.filename or "uploaded_file", content)
        text = extracted.text[:120000]
            
        messages = [
            Message(role="system", content="You are an expert data extractor for an AI agent builder. Given the text from a business document, extract the following into a valid JSON object:\n"
                                           "- 'summary': A highly detailed, comprehensive summary of the business. You MUST write at least 500 words (4-5 long paragraphs) detailing their mission, target audience, core offerings, unique selling points, and any specific policies or contact details mentioned. Do not be brief, write as much detail as possible to serve as the AI agent's primary knowledge base.\n"
                                           "- 'services': Array of up to 15 core service names or product categories.\n"
                                           "- 'faqs': A massive, detailed list of actual frequently asked questions and their answers, extracted directly from the text. Extract as much detail as possible. Format as Q&A pairs in a single descriptive text block.\n"
                                           "- 'greeting': A short, mature, professional human-like greeting for the AI agent to say (e.g. 'Hi, I'm [Name], how can I help you today?'). Keep it under 10 words. Do not use long robotic sentences.\n"
                                           "- 'chips': Array of 3-4 short phrases for quick action buttons (e.g., 'Book Appointment', 'Pricing', 'Track Order').\n"
                                           "- 'contact_message': A pre-filled WhatsApp message template a customer might send to the business (e.g. 'Hi, I would like to order...').\n"
                                           "Respond ONLY with a valid JSON object."),
            Message(role="user", content=f"Text: {text}")
        ]
        
        result = await llm.complete(messages, tier=tier, purpose="general", json_mode=True)
        data = json.loads(result.text)
        return {
            "summary": data.get("summary", "Could not determine business summary."),
            "services": data.get("services", []),
            "faqs": data.get("faqs", "No clear FAQs found on the document."),
            "greeting": data.get("greeting", "Hi! How can I help you today?"),
            "chips": data.get("chips", ["Contact Us"]),
            "contact_message": data.get("contact_message", "Hi! I want to learn more."),
            "extracted_text": text  # return extracted text so frontend can save it as knowledge
        }
    except Exception as e:
        return {
            "summary": f"Could not process document: {str(e)}",
            "services": [],
            "faqs": "Manual entry required.",
            "greeting": "Hi! How can I help you today?",
            "chips": ["Contact Us"],
            "contact_message": "Hi! I want to learn more.",
            "extracted_text": ""
        }



from app.services.insights import generate_insights

@router.get("/insights")
async def get_insights(session: admin_session, request: Request, llm: llm_router_dep) -> list[dict]:
    """Return prioritized insights for the dashboard."""
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        # Fallback if admin_session doesn't set it on request.state
        # We can extract it from the user claims if needed, but admin_session sets RLS.
        # Let's just execute a simple query to get the tenant_id in scope.
        res = await session.execute(select(func.current_setting('app.tenant_id', True)))
        tenant_id_str = res.scalar_one()
        if not tenant_id_str:
            return []
        import uuid
        tenant_id = uuid.UUID(tenant_id_str)
        
    return await generate_insights(tenant_id, session, llm)


class LeadStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["new", "contacted", "qualified", "closed", "spam"]

@router.get("/leads")
async def get_leads(session: admin_session) -> list[dict[str, object]]:
    from app.models.outcomes import Lead
    rows = await session.execute(
        select(Lead).order_by(Lead.created_at.desc()).limit(LIST_LIMIT)
    )
    return [
        {
            "id": str(lead.id),
            "lead_type": lead.lead_type,
            "conversation_id": str(lead.conversation_id),
            "contact_name": lead.contact_name,
            "contact_phone": lead.contact_phone,
            "contact_email": lead.contact_email,
            "notes": lead.notes,
            "payload": lead.payload,
            "status": lead.status,
            "created_at": lead.created_at.isoformat(),
        }
        for lead in rows.scalars()
    ]

@router.patch("/leads/{lead_id}")
async def update_lead_status(
    lead_id: uuid.UUID,
    payload: LeadStatusUpdate,
    session: admin_session,
    claims: claims_dep,
) -> dict[str, str]:
    from app.models.outcomes import Lead
    lead = (await session.execute(select(Lead).where(Lead.id == lead_id))).scalar_one_or_none()
    if not lead:
        raise NotFound("lead", str(lead_id))
        
    lead.status = payload.status
    await session.commit()
    return {"status": lead.status}

@router.get("/leads/export")
async def export_leads(session: admin_session) -> StreamingResponse:
    import csv
    import io
    from app.models.outcomes import Lead
    rows = await session.execute(select(Lead).order_by(Lead.created_at.desc()))
    leads = rows.scalars().all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Created At", "Type", "Name", "Phone", "Email", "Status", "Notes"])
    for lead in leads:
        writer.writerow([
            str(lead.id),
            lead.created_at.isoformat(),
            lead.lead_type,
            lead.contact_name or "",
            lead.contact_phone or "",
            lead.contact_email or "",
            lead.status,
            lead.notes or ""
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads.csv"}
    )
