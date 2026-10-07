"""Home-screen block API for the widget.

GET /v1/widget/home — returns an ordered list of typed blocks driven entirely by
tenant config.  The widget renders each block type natively; no business text is
hardcoded in widget.js.

Adding a new block type requires:
  1. A key in HOME_BLOCK_REGISTRY (below).
  2. One JSON schema entry in the seed data / tenant settings.
  3. One renderer in widget.js.
  No changes to this file or any other Python file.

Block fields understood by every block:
  type        – discriminator (see registry).
  id          – stable key for analytics (impressions, clicks).
  enabled     – optional bool, defaults True.
  order       – integer, lower = higher on screen.
  schedule    – optional {start, end} ISO-8601 dates; block hidden outside window.
  page_match  – optional list of URL substrings; block shown only on matching pages.
                Empty list = show everywhere.
  analytics   – {impression_event, click_event} strings sent to the analytics sink.

The renderer is deliberately thin: it validates types and enforces scheduling, then
hands the raw block dict to the widget.  Business logic lives in config, not code.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    bypass_session_dep,
    limit_per_ip,
    settings_dep,
    widget_session_dep,
    widget_tenant_dep,
)
from app.db.rls import set_tenant
from app.models.catalog import CatalogItem

router = APIRouter(prefix="/v1/widget", tags=["widget_home"])

# ---------------------------------------------------------------------------
# Block registry — the single source of truth for every block type the widget
# can render.  Each entry is (type_name, required_fields, description).
# ---------------------------------------------------------------------------
HOME_BLOCK_REGISTRY: dict[str, dict[str, Any]] = {
    "hero": {
        "required": [],
        "description": "Greeting card with avatar, name, status and optional tagline.",
    },
    "ask_anything": {
        "required": [],
        "description": "Search bar that opens chat with pre-filled text.",
    },
    "resume_conversation": {
        "required": [],
        "description": "Resume the last open conversation if one exists.",
    },
    "announcement": {
        "required": ["title", "body"],
        "description": "Time-boxed banner with optional link.",
    },
    "info_status": {
        "required": [],
        "description": "Hours, response-time and availability info.",
    },
    "quick_actions": {
        "required": ["actions"],
        "description": "Chip grid that launches a named task flow.",
    },
    "featured_items": {
        "required": ["entity_type"],
        "description": "Query-driven catalog cards pulled from the database.",
    },
    "link_cards": {
        "required": ["links"],
        "description": "Icon + title + subtitle cards that open a URL or flow.",
    },
    "faq_list": {
        "required": [],
        "description": "Top questions drawn from knowledge chunks.",
    },
    "contact_actions": {
        "required": [],
        "description": "WhatsApp / phone / email built server-side from number + template.",
    },
}


def _is_scheduled(block: dict[str, Any], now: datetime) -> bool:
    """Return True when the block should be visible at `now`."""
    schedule = block.get("schedule") or {}
    start_str = schedule.get("start")
    end_str = schedule.get("end")
    if start_str:
        try:
            start = datetime.fromisoformat(start_str)
            if start.tzinfo is None:
                start = start.replace(tzinfo=UTC)
            if now < start:
                return False
        except ValueError:
            pass
    if end_str:
        try:
            end = datetime.fromisoformat(end_str)
            if end.tzinfo is None:
                end = end.replace(tzinfo=UTC)
            if now >= end:
                return False
        except ValueError:
            pass
    return True


def _page_matches(block: dict[str, Any], page_url: str) -> bool:
    """Return True when block has no page filter or the page URL matches one."""
    patterns: list[str] = block.get("page_match") or []
    if not patterns:
        return True
    return any(pat.lower() in page_url.lower() for pat in patterns)


async def _hydrate_featured(
    block: dict[str, Any],
    session: AsyncSession,
    tenant_id: uuid.UUID,
) -> dict[str, Any]:
    """Replace a featured_items block's config with real catalog rows."""
    entity_type: str | None = block.get("entity_type")
    tags: list[str] = block.get("tags") or []
    limit: int = min(int(block.get("limit") or 3), 6)
    sort: str = block.get("sort") or "random"

    stmt = (
        select(CatalogItem)
        .where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.status == "active",
            CatalogItem.is_published.is_(True),
        )
    )
    if entity_type:
        stmt = stmt.where(CatalogItem.entity_type == entity_type)
    if tags:
        # Match items whose description or name contains any of the tags
        conditions = []
        for tag in tags[:6]:
            conditions.append(CatalogItem.name.ilike(f"%{tag}%"))
            conditions.append(CatalogItem.description.ilike(f"%{tag}%"))
        stmt = stmt.where(or_(*conditions))

    if sort == "random":
        stmt = stmt.order_by(func.random())
    elif sort == "name":
        stmt = stmt.order_by(CatalogItem.name)

    stmt = stmt.limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    existing_items = [it for it in (block.get("items") or []) if isinstance(it, dict)]

    if not rows and existing_items:
        return block

    existing_img_map = {
        str(it.get("name") or "").strip().lower(): (it.get("image_url") or it.get("image"))
        for it in existing_items
    }

    items = []
    for row in rows:
        img = None
        if row.media and isinstance(row.media, list) and len(row.media) > 0:
            first = row.media[0]
            if isinstance(first, dict):
                img = first.get("url")
            elif isinstance(first, str):
                img = first
        if not img and isinstance(row.attributes, dict):
            img = row.attributes.get("image_url") or row.attributes.get("image")
        if not img:
            img = existing_img_map.get(str(row.name or "").strip().lower())

        items.append({
            "id": str(row.id),
            "entity_type": row.entity_type,
            "name": row.name,
            "description": (row.description or "")[:200],
            "image": img,
            "image_url": img,
            "price_state": row.price_state,
            "price_min": float(row.price_min) if row.price_min else None,
            "currency": row.currency,
            "availability_state": row.availability_state,
            "attributes": row.attributes or {},
        })

    return {**block, "items": items or existing_items}


def _build_contact_actions(
    block: dict[str, Any],
    tenant_settings: dict[str, Any],
) -> dict[str, Any]:
    """Build contact action URLs server-side from number + message template.

    The widget never constructs wa.me links — the server does, so the phone
    number and message template live in tenant config and never touch the client.
    """
    actions_config: list[dict[str, Any]] = block.get("actions") or []
    # Fallback to top-level tenant actions if the block doesn't define its own
    if not actions_config:
        actions_config = tenant_settings.get("actions") or []

    built: list[dict[str, Any]] = []
    for action in actions_config:
        kind = str(action.get("kind") or "link")
        value = str(action.get("value") or "")
        label = str(action.get("label") or "Contact us")
        action_id = str(action.get("id") or kind)

        if kind == "whatsapp":
            # Build wa.me from a phone number + message template
            number = re.sub(r"[^0-9+]", "", value)
            template = str(action.get("message_template") or "Hi, I'd like to know more")
            import urllib.parse
            wa_url = f"https://wa.me/{number}?text={urllib.parse.quote(template)}"
            built.append({"id": action_id, "kind": "whatsapp", "label": label, "url": wa_url})
        elif kind == "phone":
            built.append({"id": action_id, "kind": "phone", "label": label, "url": f"tel:{value}"})
        elif kind == "email":
            subject = urllib.parse.quote(str(action.get("subject") or "Enquiry"))
            built.append({"id": action_id, "kind": "email", "label": label, "url": f"mailto:{value}?subject={subject}"})
        elif kind == "link":
            built.append({"id": action_id, "kind": "link", "label": label, "url": value})

    return {**block, "actions": built}


@router.get("/home", dependencies=[Depends(limit_per_ip)])
async def get_home_blocks(
    request: Request,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
    page_url: str = Query(default="", max_length=2048),
) -> dict[str, Any]:
    """Return the ordered, filtered, scheduled, hydrated block list for the home tab.

    This is the only endpoint the Home tab calls on open.  The widget renders
    whatever blocks come back; it never knows about the ones that were filtered.
    """
    tenant = resolved.tenant
    tenant_settings: dict[str, Any] = tenant.settings or {}

    # Re-set RLS so the catalog query below is tenant-scoped
    from app.db.rls import clear_bypass_rls
    await clear_bypass_rls(session)
    await set_tenant(session, str(tenant.id))

    now = datetime.now(UTC)
    raw_blocks: list[dict[str, Any]] = list(
        tenant_settings.get("home_blocks") or _default_home_blocks(tenant_settings)
    )

    # Sort by order field, defaulting to list position
    for i, b in enumerate(raw_blocks):
        b.setdefault("order", i)
    raw_blocks.sort(key=lambda b: b["order"])

    result: list[dict[str, Any]] = []
    for block in raw_blocks:
        if not block.get("enabled", True):
            continue
        if not _is_scheduled(block, now):
            continue
        if page_url and not _page_matches(block, page_url):
            continue

        btype = block.get("type")
        if btype not in HOME_BLOCK_REGISTRY:
            continue

        if btype == "featured_items":
            block = await _hydrate_featured(block, session, tenant.id)
        elif btype == "contact_actions":
            block = _build_contact_actions(block, tenant_settings)

        result.append(block)

    return {
        "blocks": result,
        "branding": tenant_settings.get("branding") or {},
        "persona_name": tenant_settings.get("persona_name") or "",
    }


def _default_home_blocks(settings: dict[str, Any]) -> list[dict[str, Any]]:
    """Minimal fallback blocks for tenants that haven't configured home_blocks yet."""
    return [
        {
            "type": "hero",
            "id": "hero",
            "order": 0,
        },
        {
            "type": "ask_anything",
            "id": "ask_anything",
            "order": 1,
            "placeholder": "Ask me anything…",
        },
        {
            "type": "quick_actions",
            "id": "quick_actions",
            "order": 2,
            "actions": [
                {"id": c.get("id"), "label": c.get("label"), "kind": c.get("kind")}
                for c in (settings.get("chips") or [])
            ],
        },
        {
            "type": "contact_actions",
            "id": "contact",
            "order": 3,
        },
    ]
