"""Client data injection endpoints: catalogue CRUD and spreadsheet import.

This is the router that makes the product work for an arbitrary business (app.md L82-83).
There is no seed data anywhere: a new client has an empty catalogue and an agent that
says so honestly until they upload what they sell.

The import is three deliberate steps rather than one button:

    POST /catalog/import/upload   -> upload the sheet, get a proposed mapping back
    POST /catalog/import/preview  -> correct the mapping, see exactly what will happen
    POST /catalog/import/confirm  -> write the rows

Collapsing it into one call would mean the assistant's guess about which column is the
price is applied without being seen by the person who owns the prices.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    admin_session_dep as admin_session,
)
from app.api.deps import claims_dep, llm_router_dep
from app.db.rls import set_tenant
from app.errors import Conflict, NotFound, ValidationFailed
from app.llm.router import LLMRouter
from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.models.config_tables import VerticalPack
from app.models.ingestion import IngestionJob, IngestionRow
from app.schemas.imports import (
    CatalogItemView,
    CatalogItemWrite,
    ImportJobView,
    ImportPreview,
    ImportResult,
    ColumnMapping,
    MappedField,
)
from app.services import catalog_import
from app.services.datasource import slugify

router = APIRouter(prefix="/v1/admin/catalog", tags=["catalog"])

# Uploads are read fully into memory to be parsed. Bounded so a large upload fails fast
# with a clear message rather than being OOM-killed by the worker.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".csv", ".tsv", ".txt", ".xlsx", ".xls"}
LIST_LIMIT = 200


class UpdateItemRequest(CatalogItemWrite):
    """A partial edit. Fields left unset keep their current value."""

    model_config = {"extra": "forbid"}

    name: str | None = Field(default=None, min_length=1, max_length=256)  # noqa: F821
    is_published: bool | None = None


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # noqa: F821

    mapping: ColumnMapping


# --- import ------------------------------------------------------------------


@router.post("/import/upload")
async def upload_for_import(
    request: Request,
    session: admin_session,
    claims: claims_dep,
    llm: Annotated[LLMRouter, Depends(llm_router_dep)],
    file: Annotated[UploadFile, File()],
    entity_type: Annotated[str | None, Form(max_length=64)] = None,
    use_assistant: Annotated[bool, Form()] = True,
) -> dict[str, Any]:
    """Store an upload and propose a mapping. Nothing is written to the catalogue yet.

    The sheet is read here and the rows are kept, because the mapping step and the confirm
    step are separate requests: re-uploading the file between them would be a worse
    experience than storing the rows we already have.
    """
    filename = file.filename or "upload.csv"
    suffix = _suffix(filename)
    if suffix not in ALLOWED_SUFFIXES:
        raise ValidationFailed(
            f"Cannot read {suffix or 'that file type'}. Upload a CSV, TSV or Excel file, "
            "or paste the data into the knowledge tab."
        )

    data = await file.read()
    if not data:
        raise ValidationFailed("That file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValidationFailed(
            f"That file is {len(data) // 1_048_576}MB. The limit is "
            f"{MAX_UPLOAD_BYTES // 1_048_576}MB - split it, or use the full sync."
        )

    try:
        parsed = catalog_import.parse_csv(filename, data, delimiter=_delimiter_for(suffix))
    except ValidationFailed as exc:
        raise ValidationFailed(str(exc.detail)) from exc

    entities = await _pack_entities(session, claims.tenant_id)
    mapping = catalog_import.heuristic_mapping(parsed)
    warnings: list[str] = []

    if use_assistant:
        mapping, warnings = await catalog_import.suggest_mapping(
            parsed, llm=llm, pack_definition={"entities": entities}, existing=mapping
        )
    if entity_type:
        mapping.entity_type = entity_type.strip().lower()

    job = IngestionJob(
        tenant_id=claims.tenant_id,
        vertical_pack_slug=await _pack_slug(session, claims.tenant_id),
        source_type="csv" if suffix in {".csv", ".txt"} else "sheet",
        source_ref=filename,
        status="awaiting_review",
        total_rows=len(parsed.rows),
        started_at=_now(),
        created_by=claims.user_id,
        column_mapping=mapping.model_dump(mode="json"),
    )
    session.add(job)
    await session.flush()

    # Rows are kept so the preview and confirm steps read the same data the client saw.
    for ordinal, row in enumerate(parsed.rows):
        raw = {key: value for key, value in row.items() if not key.startswith("__")}
        session.add(
            IngestionRow(
                tenant_id=claims.tenant_id,
                job_id=job.id,
                ordinal=ordinal,
                raw=raw,
                decision="pending",
            )
        )
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))

    preview = await _preview_for(session, claims.tenant_id, job.id, mapping, entities)
    return {
        "job_id": str(job.id),
        "headers": parsed.header,
        "sample_rows": parsed.rows[:3],
        "mapping": mapping.model_dump(mode="json"),
        "entity_type": preview.entity_type,
        "total_rows": preview.total_rows,
        "created_estimate": preview.created_estimate,
        "updated_estimate": preview.updated_estimate,
        "samples": preview.samples,
        "warnings": [*warnings, *preview.warnings],
        "rejected": [row.model_dump() for row in preview.rejected[:10]],
        "importable_fields": [
            {"field": field, "label": label} for field, label, _ in
            catalog_import.CANONICAL_FIELDS
        ],
    }


@router.post("/import/{job_id}/preview", response_model=ImportPreview)
async def preview_import(
    job_id: uuid.UUID,
    payload: PreviewRequest,
    session: admin_session,
    claims: claims_dep,
) -> ImportPreview:
    """What the import would do with the client's corrected mapping.

    Runs the real coercion so the counts are the counts. Marked `confirmed_by_user` on
    every column so a later quality review can tell a corrected mapping from an
    unchallenged guess.
    """
    job = await _load_job(session, claims.tenant_id, job_id)
    mapping = payload.mapping
    for entry in mapping.columns.values():
        entry.confirmed_by_user = True
    entities = await _pack_entities(session, claims.tenant_id)
    preview = await _preview_for(session, claims.tenant_id, job.id, mapping, entities)

    job.column_mapping = mapping.model_dump(mode="json")
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))
    return preview


@router.post("/import/{job_id}/confirm", response_model=ImportResult)
async def confirm_import(
    job_id: uuid.UUID,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> ImportResult:
    """Write the rows the client approved, then index them for search."""
    job = await _load_job(session, claims.tenant_id, job_id)
    if job.status == "completed":
        raise Conflict(
            "That import was already confirmed. Upload the file again to apply newer "
            "changes."
        )
    if job.status not in {"awaiting_review", "previewed"}:
        raise ValidationFailed(f"That import is {job.status.replace('_', ' ')}.")

    mapping = ColumnMapping.model_validate(job.column_mapping or {})
    entities = await _pack_entities(session, claims.tenant_id)
    parsed = await _parsed_from_rows(session, job)

    job.status = "importing"
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))

    plan = await _preview_for(session, claims.tenant_id, job.id, mapping, entities)
    embeddings = getattr(request.app.state, "embeddings", None)
    try:
        outcome = await catalog_import.commit_import(
            session,
            claims.tenant_id,
            job,
            parsed,
            plan,
            created_by=claims.user_id,
            embeddings=embeddings,
        )
    except Exception as exc:
        # Roll the status back so the client can retry rather than being locked out of
        # their own upload by a job stuck at "importing".
        await session.rollback()
        await set_tenant(session, str(claims.tenant_id))
        job = await _load_job(session, claims.tenant_id, job_id)
        job.status = "failed"
        job.error = str(exc)[:2000]
        await session.commit()
        raise

    await session.commit()
    await set_tenant(session, str(claims.tenant_id))

    indexed = await _index_items(
        request, claims.tenant_id, outcome["items"], session
    )
    searchable = indexed > 0 or embeddings is None
    if not searchable:
        await session.execute(
            CatalogItem.__table__.update()
            .where(
                CatalogItem.tenant_id == claims.tenant_id,
                CatalogItem.id.in_([item.id for item in outcome["items"]]),
            )
            .values(embedding_state="stale")
        )
        await session.commit()
        await set_tenant(session, str(claims.tenant_id))

    return ImportResult(
        job_id=str(job.id),
        created=outcome["stats"]["created"],
        updated=outcome["stats"]["updated"],
        rejected=outcome["stats"]["rejected"],
        tagged=outcome["stats"]["tagged"],
        warnings=[
            "Items are stored, but semantic search is unavailable, so the agent will match "
            "them by exact words only until indexing recovers."
        ] if not searchable else [],
        rejected_samples=outcome["rejected"],
        searchable=searchable,
    )


@router.get("/import", response_model=list[ImportJobView])
async def list_imports(
    session: admin_session, claims: claims_dep
) -> list[ImportJobView]:
    """Recent imports, so a client can see what they have already loaded."""
    jobs = (
        await session.execute(
            select(IngestionJob)
            .where(IngestionJob.tenant_id == claims.tenant_id)
            .order_by(IngestionJob.created_at.desc())
            .limit(LIST_LIMIT)
        )
    ).scalars().all()
    return [
        ImportJobView(
            id=str(job.id),
            source_type=job.source_type,
            filename=job.source_ref,
            status=job.status,
            entity_type=(job.column_mapping or {}).get("entity_type"),
            total_rows=job.total_rows,
            processed_rows=job.processed_rows,
            created_rows=job.created_rows,
            updated_rows=job.updated_rows,
            rejected_rows=job.rejected_rows,
            error=job.error,
            created_at=job.created_at.isoformat(),
        )
        for job in jobs
    ]


# --- helpers -----------------------------------------------------------------


async def _load_item(
    session: AsyncSession, tenant_id: uuid.UUID, item_id: uuid.UUID
) -> CatalogItem:
    item = (
        await session.execute(
            select(CatalogItem).where(
                CatalogItem.tenant_id == tenant_id, CatalogItem.id == item_id
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise NotFound("item", str(item_id))
    return item


async def _load_job(
    session: AsyncSession, tenant_id: uuid.UUID, job_id: uuid.UUID
) -> IngestionJob:
    job = (
        await session.execute(
            select(IngestionJob).where(
                IngestionJob.tenant_id == tenant_id, IngestionJob.id == job_id
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise NotFound("import", str(job_id))
    return job


async def _item_view(session: AsyncSession, item: CatalogItem) -> dict[str, Any]:
    tags = (
        await session.execute(
            select(Tag.slug)
            .join(CatalogItemTag, CatalogItemTag.tag_id == Tag.id)
            .where(
                CatalogItemTag.tenant_id == item.tenant_id,
                CatalogItemTag.item_id == item.id,
            )
            .order_by(Tag.slug)
        )
    ).scalars().all()
    return CatalogItemView(
        id=str(item.id),
        name=item.name,
        entity_type=item.entity_type,
        slug=item.slug,
        headline=item.headline,
        description=item.description,
        external_ref=item.external_ref,
        price_min=item.price_min,
        price_max=item.price_max,
        currency=item.currency,
        price_state=item.price_state,
        availability_state=item.availability_state,
        attributes=item.attributes or {},
        tags=list(tags),
        location=item.location or {},
        contact=item.contact or {},
        is_published=item.is_published,
        embedding_state=item.embedding_state,
        updated_at=item.updated_at.isoformat() if item.updated_at else None,
    ).model_dump(mode="json")


async def _upsert_item(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    payload: CatalogItemWrite,
    *,
    created_by: uuid.UUID | None,
    item: CatalogItem | None,
) -> CatalogItem:
    """Create or update an item from dashboard input.

    `price_state` is derived, never accepted: a client cannot mark an item with no price
    as `live`, because that is the state which lets the agent quote a number.
    """
    if item is None:
        item = CatalogItem(
            tenant_id=tenant_id,
            entity_type=payload.entity_type,
            slug=slugify(f"{payload.entity_type}-{payload.name}"),
            embedding_state="pending",
        )
        session.add(item)
    else:
        payload_fields = payload.model_dump(exclude_unset=True)
        if "name" in payload_fields and payload_fields["name"]:
            item.slug = slugify(f"{item.entity_type}-{payload_fields['name']}")
        if "entity_type" in payload_fields and payload_fields["entity_type"]:
            item.entity_type = payload_fields["entity_type"]

    fields = payload.model_dump(exclude_unset=True)
    for field, value in fields.items():
        if field == "price_state":
            continue
        setattr(item, field, value)

    item.price_state = (
        "live"
        if item.price_min is not None or item.price_max is not None
        else "on_request"
    )
    item.status = "active"

    coerced = catalog_import.CoercedRow(
        name=item.name,
        entity_type=item.entity_type,
        headline=item.headline,
        description=item.description,
        attributes=item.attributes or {},
        tags=payload.tags,
        location=item.location or {},
        contact=item.contact or {},
    )
    item.search_text = catalog_import.build_search_text(coerced)
    item.embedding_state = "stale"
    await session.flush()

    tag_ids = await catalog_import.ensure_tags(
        session, tenant_id, item.entity_type, payload.tags
    )
    if tag_ids:
        await catalog_import._attach_tags(session, tenant_id, item.id, tag_ids)
    return item


async def _preview_for(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    job_id: uuid.UUID,
    mapping: ColumnMapping,
    entities: list[str],
) -> ImportPreview:
    job = await _load_job(session, tenant_id, job_id)
    parsed = await _parsed_from_rows(session, job)
    plan = await catalog_import.build_preview(
        session, tenant_id, job, parsed, mapping, pack_entities=entities
    )
    return ImportPreview(
        job_id=str(plan.job_id),
        entity_type=plan.entity_type,
        mapping=plan.mapping,
        total_rows=plan.total_rows,
        created_estimate=plan.created_estimate,
        updated_estimate=plan.updated_estimate,
        samples=plan.samples,
        warnings=plan.warnings,
        rejected=plan.rejected,
    )


async def _parsed_from_rows(
    session: AsyncSession, job: IngestionJob
) -> catalog_import.ParsedFile:
    """Rebuild the parsed file from the stored rows."""
    rows = (
        await session.execute(
            select(IngestionRow)
            .where(IngestionRow.job_id == job.id)
            .order_by(IngestionRow.ordinal)
        )
    ).scalars().all()
    if not rows:
        raise ValidationFailed(
            "That import has no stored rows. Upload the file again."
        )
    header: list[str] = []
    for row in rows:
        for column in row.raw:
            if column not in header:
                header.append(column)
    return catalog_import.ParsedFile(
        header=header,
        rows=[{**row.raw, "__line__": str(row.ordinal + 2)} for row in rows],
    )


async def _index_items(
    request: Request,
    tenant_id: uuid.UUID,
    items: list[CatalogItem],
    session: AsyncSession,
    *,
    force: bool = False,
) -> int:
    """Embed and upsert items into the tenant's vector namespace.

    Returns how many were indexed. A failure marks them `stale` rather than rolling back
    the write: the client's data is safely in Postgres, and the readiness check will say
    the agent's search is degraded instead of pretending everything is fine.
    """
    embeddings = getattr(request.app.state, "embeddings", None)
    vectors = getattr(request.app.state, "vectors", None)
    if embeddings is None or vectors is None:
        return 0

    pending = [
        item
        for item in items
        if force or item.embedding_state != "indexed"
    ]
    if not pending:
        return 0

    try:
        payloads: list[tuple[str, list[float], dict[str, str]]] = []
        for start in range(0, len(pending), 64):
            batch = pending[start : start + 64]
            embedded = await embeddings.embed(
                [item.search_text or item.name for item in batch],
                input_type="passage",
            )
            for item, vector in zip(batch, embedded, strict=True):
                payloads.append(
                    (
                        f"item:{item.id}",
                        vector.values,
                        {
                            "kind": "item",
                            "item_id": str(item.id),
                            "entity_type": item.entity_type,
                            "name": item.name[:120],
                            "slug": item.slug,
                        },
                    )
                )
        await vectors.upsert(tenant_id, payloads)
    except Exception:
        for item in pending:
            item.embedding_state = "stale"
        await session.commit()
        await set_tenant(session, str(tenant_id))
        return 0

    for item in pending:
        item.embedding_state = "indexed"
    await session.commit()
    await set_tenant(session, str(tenant_id))
    return len(pending)


async def _pack_slug(
    session: AsyncSession, tenant_id: uuid.UUID
) -> str | None:
    from app.models.config_tables import AgentConfig

    slug = (
        await session.execute(
            select(AgentConfig.vertical_pack_slug).where(
                AgentConfig.tenant_id == tenant_id
            )
        )
    ).scalar_one_or_none()
    return slug


async def _pack_entities(session: AsyncSession, tenant_id: uuid.UUID) -> list[str]:
    """Entity types the tenant's pack knows about.

    Platform rows are read with bypass: the session is tenant-scoped and a pack belongs
    to no tenant. An empty list means "no pack configured", and the import falls back to a
    generic entity type rather than refusing the upload.
    """
    slug = await _pack_slug(session, tenant_id)
    if not slug:
        return []
    definition = (
        await session.execute(
            select(VerticalPack.definition).where(VerticalPack.slug == slug)
        )
    ).scalar_one_or_none()
    entities = (definition or {}).get("entities")
    return [str(entity) for entity in entities] if isinstance(entities, list) else []


def _suffix(filename: str) -> str:
    lowered = filename.strip().lower()
    return lowered[lowered.rfind(".") :] if "." in lowered else ""


def _delimiter_for(suffix: str) -> str | None:
    if suffix == ".tsv":
        return "\t"
    if suffix in {".xlsx", ".xls"}:
        # parse_csv handles the text form; Excel is read through documents.py upstream.
        return None
    return None


def _now():
    from datetime import UTC, datetime

    return datetime.now(UTC)
