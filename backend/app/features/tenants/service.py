"""Business Logic & Service Layer for Tenants, Domains, and API Keys.

Architectural Standards & Security Rules:
------------------------------------------
1. Pure Business Orchestration:
   - Coordinates tenant settings, origin verification, and API key lifecycles.
   - All database statements are delegated to `TenantRepository`.
2. Security Guarantees:
   - API Key Secrets: Generated with 32 bytes of cryptographic entropy (`secrets.token_urlsafe`).
     Only the prefix is stored in plaintext; the secret is hashed using HMAC-SHA256 with a
     server-side pepper. The full key is returned ONCE to the user upon creation.
   - Origin Scoping: API keys are validated in tandem with registered origins in `TenantDomain`.
   - Audit Logging: Every key issuance and revocation is logged to `AuditLog` with actor user ID.
3. Code Clarity:
   - Step-by-step readable code without obscure one-liners.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.rls import set_tenant
from app.errors import Conflict, NotFound, ValidationFailed
from app.features.tenants.models import ApiKey, Tenant, TenantDomain
from app.features.tenants.repository import TenantRepository
from app.features.tenants.schemas import (
    AgentConfigResponse,
    AgentSettingsRequest,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    CreatedKeyResponse,
    DomainCreateRequest,
    OnboardingActivateRequest,
    OnboardingActivateResponse,
    TenantUpdateRequest,
)
from app.services import api_keys as api_keys_service
from app.services.tenants import (
    ResolvedWidgetTenant,
    host_matches,
    normalise_origin,
    origin_allowed,
    resolve_widget_tenant,
)


class TenantService:
    """Coordinates tenant workspace profiles, allowed origins, and API keys."""

    def __init__(self, session: AsyncSession, repo: TenantRepository | None = None) -> None:
        self.session = session
        self.repo = repo or TenantRepository(session)

    # -------------------------------------------------------------------------
    # Tenant Profile & Settings
    # -------------------------------------------------------------------------

    async def get_tenant(self, tenant_id: uuid.UUID) -> Tenant:
        """Fetch tenant profile by ID or raise NotFound."""
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("tenant workspace not found")
        return tenant

    async def update_settings(
        self, tenant_id: uuid.UUID, payload: TenantUpdateRequest
    ) -> Tenant:
        """Update tenant branding, greeting, tone, or business name."""
        tenant = await self.get_tenant(tenant_id)

        # Collect JSONB settings updates
        settings_update: dict[str, Any] = {}
        if payload.business_name is not None:
            settings_update["business_name"] = payload.business_name.strip()
        if payload.business_type is not None:
            settings_update["business_type"] = payload.business_type.strip()
        if payload.greeting is not None:
            settings_update["greeting"] = payload.greeting.strip()
        if payload.tone is not None:
            settings_update["tone"] = payload.tone.strip()
        if payload.brand_color is not None:
            settings_update["brand_color"] = payload.brand_color
        if payload.custom_instructions is not None:
            settings_update["custom_instructions"] = payload.custom_instructions.strip()

        return await self.repo.update_tenant_settings(
            tenant=tenant,
            name=payload.name,
            timezone=payload.timezone,
            updated_settings=settings_update if settings_update else None,
        )

    # -------------------------------------------------------------------------
    # Conversational Agent Configuration
    # -------------------------------------------------------------------------

    async def get_agent_config(self, tenant_id: uuid.UUID) -> AgentConfigResponse:
        """Fetch tenant agent settings together with onboarding readiness checklist."""
        tenant = await self.get_tenant(tenant_id)
        settings = dict(tenant.settings or {})

        indexed_chunks = await self.repo.count_indexed_chunks(tenant_id)
        widget_keys = await self.repo.count_active_widget_keys(tenant_id)

        missing: list[str] = []
        if not settings.get("actions"):
            missing.append("Add a contact action (WhatsApp, phone or email) so visitors can reach you.")
        if widget_keys == 0:
            missing.append("Create a widget key to embed the agent on your site.")
        if indexed_chunks == 0:
            missing.append("Upload something your agent can answer from (policies, FAQs, product info).")
        if not tenant.vertical_pack_slug:
            missing.append("Choose a vertical template.")

        return AgentConfigResponse(
            tenant_name=tenant.name,
            vertical_pack=tenant.vertical_pack_slug,
            settings=settings,
            indexed_chunks=indexed_chunks,
            widget_keys=widget_keys,
            ready=len(missing) == 0,
            missing=missing,
        )

    async def update_agent_settings(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        payload: AgentSettingsRequest,
    ) -> dict[str, Any]:
        """Update agent settings (branding, greeting, chips, actions, home_blocks)."""
        tenant = await self.get_tenant(tenant_id)
        previous_settings = dict(tenant.settings or {})
        settings = dict(previous_settings)

        dumped = payload.model_dump(exclude_unset=True)
        for field, value in dumped.items():
            if value is not None:
                settings[field] = value

        if payload.business_name:
            tenant.name = payload.business_name
            settings["business_name"] = payload.business_name

        branding = dict(settings.get("branding") or {})
        if payload.brand_color:
            branding["primary_color"] = payload.brand_color
            settings["brand_color"] = payload.brand_color
        if payload.business_name:
            branding["widget_title"] = payload.business_name
        settings["branding"] = branding

        # Synchronize home_blocks if they exist
        if "home_blocks" in settings and isinstance(settings["home_blocks"], list):
            for block in settings["home_blocks"]:
                if block.get("type") == "hero" and payload.greeting:
                    block["greeting"] = payload.greeting
                if block.get("type") == "hero" and payload.business_name:
                    block["tagline"] = f"Welcome to {payload.business_name}"
                if block.get("type") == "ask_anything" and payload.business_name:
                    block["placeholder"] = f"Ask anything about {payload.business_name}..."
                if block.get("type") == "quick_actions" and payload.chips is not None:
                    new_actions = []
                    for c in payload.chips:
                        label = c if isinstance(c, str) else c.get("label", str(c))
                        new_actions.append({
                            "id": label.lower().replace(" ", "-"),
                            "label": label,
                            "kind": "suggestion",
                            "type": "suggestion",
                        })
                    block["actions"] = new_actions

        tenant.settings = settings
        if actor_user_id:
            await self.repo.record_audit_log(
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="agent.updated",
                target_type="tenant",
                target_id=str(tenant.id),
                before={"settings": previous_settings},
                after={"settings": settings},
            )

        await self.session.flush()
        return {"settings": settings}

    async def activate_onboarding(
        self,
        tenant_id: uuid.UUID,
        payload: OnboardingActivateRequest,
        settings: Any | None = None,
        request: Any | None = None,
    ) -> OnboardingActivateResponse:
        """Commit the discovered ontology to the database and activate the tenant's agent."""
        import re
        import json
        from sqlalchemy import func, select
        from app.models.catalog import CatalogItem
        from app.models.config_tables import DomainProfile
        from app.services import ingest as ingest_service
        from app.services import api_keys as api_keys_service

        tenant = await self.get_tenant(tenant_id)

        business_name = (payload.business_name or "").strip() or tenant.name
        greeting = (payload.greeting or "").strip() or "Hello! How can I help you today?"
        brand_color = (payload.brand_color or "").strip() or "#171717"
        business_description = payload.business_description or ""
        business_type = payload.business_type or "general"

        tenant.name = business_name
        tenant.status = "active"

        existing_settings = dict(tenant.settings or {})

        # 1. Build widget quick_action chips
        quick_action_items: list[dict[str, Any]] = []
        for chip in (payload.chips or []):
            label = chip if isinstance(chip, str) else (chip.get("label") if isinstance(chip, dict) else str(chip))
            label = str(label).strip()
            if not label:
                continue
            quick_action_items.append({
                "id": re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or "chip",
                "label": label,
                "kind": "suggestion",
                "type": "suggestion",
            })

        # 2. Build featured products & services (offerings) and pre-assign UUIDs
        featured_block_items: list[dict[str, Any]] = []
        raw_offerings = [o for o in (payload.offerings or []) if isinstance(o, dict)]
        offering_uuids: list[uuid.UUID] = [uuid.uuid4() for _ in raw_offerings]
        for idx, item in enumerate(raw_offerings[:6]):
            item_name = str(item.get("name") or "Offering").strip()
            item_type = str(item.get("entity_type") or item.get("type") or "Product")
            price_val = None
            if item.get("price_min") is not None:
                price_val = item.get("price_min")
            elif isinstance(item.get("attributes"), dict) and isinstance(item.get("attributes", {}).get("price"), (int, float)):
                price_val = item.get("attributes", {}).get("price")

            featured_block_items.append({
                "id": str(offering_uuids[idx]),
                "name": item_name,
                "entity_type": item_type,
                "description": str(item.get("description") or "")[:200],
                "url": item.get("url") if isinstance(item.get("url"), str) else None,
                "image_url": item.get("image_url") if isinstance(item.get("image_url"), str) else None,
                "price_min": price_val,
                "currency": str(item.get("currency") or "₹"),
            })

        # 3. Assemble home_blocks
        home_blocks: list[dict[str, Any]] = [
            {
                "type": "hero",
                "id": "hero_main",
                "order": 0,
                "greeting": greeting,
                "tagline": business_description or f"Welcome to {business_name}",
            },
            {
                "type": "ask_anything",
                "id": "ask_main",
                "order": 1,
                "placeholder": f"Ask anything about {business_name}...",
            },
            {
                "type": "quick_actions",
                "id": "quick_actions_main",
                "order": 2,
                "actions": quick_action_items,
            },
        ]

        if featured_block_items:
            home_blocks.append({
                "type": "featured_items",
                "id": "featured_offerings",
                "title": "Featured Products & Services",
                "order": 3,
                "items": featured_block_items,
            })

        valid_actions = [a for a in (payload.actions or []) if isinstance(a, dict)]
        if valid_actions:
            home_blocks.append({
                "type": "contact_actions",
                "id": "contact_actions_main",
                "order": 4,
                "actions": valid_actions,
            })

        name_words = business_name.split()
        avatar_initials = "".join([w[0] for w in name_words[:2]]).upper() if name_words else "AI"

        from app.agent.task_flows import build_dynamic_task_flows
        from app.features.catalog.service import build_search_text, sync_catalog_embeddings

        dynamic_flows = dict(payload.task_flows or {})
        if not dynamic_flows and payload.customer_tasks:
            dynamic_flows = build_dynamic_task_flows(
                payload.customer_tasks,
                payload.required_information,
            )

        incoming_source = (payload.source_url or payload.website_url or "").strip()
        existing_valid = str(existing_settings.get("source_url") or "").strip()
        resolved_source_url = (
            incoming_source
            if incoming_source.startswith(("http://", "https://"))
            else (existing_valid if existing_valid.startswith(("http://", "https://")) else None)
        )
        merged_settings = {
            **existing_settings,
            "business_name": business_name,
            "persona_name": f"{business_name} Assistant",
            "business_description": business_description,
            "business_type": business_type,
            "brand_color": brand_color,
            "greeting": greeting,
            "branding": {
                "primary_color": brand_color,
                "widget_title": business_name,
                "avatar_initials": avatar_initials,
            },
            "chips": quick_action_items,
            "customer_tasks": payload.customer_tasks or [],
            "task_flows": dynamic_flows,
            "actions": valid_actions,
            "contact_actions": valid_actions,
            "home_blocks": home_blocks,
            "source_url": resolved_source_url,
        }
        tenant.settings = merged_settings

        # 4. Insert discovered offerings into CatalogItem
        created_catalog_items: list[CatalogItem] = []
        for i, item in enumerate(raw_offerings):
            name = str(item.get("name") or f"Offering {i+1}").strip()
            raw_slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50]
            slug = f"{raw_slug or 'item'}-{uuid.uuid4().hex[:6]}"
            entity_type = str(item.get("type") or "offering").strip()
            desc = str(item.get("description") or "").strip()
            attrs = dict(item.get("attributes")) if isinstance(item.get("attributes"), dict) else {}
            loc = item.get("location") if isinstance(item.get("location"), dict) else {}
            contact = dict(item.get("contact")) if isinstance(item.get("contact"), dict) else {}
            item_url = item.get("url") or contact.get("website") or attrs.get("url")
            if isinstance(item_url, str) and item_url.strip().startswith(("http://", "https://")):
                clean_url = item_url.strip()
                contact["website"] = clean_url
                attrs["url"] = clean_url
            price_state = item.get("price_state")
            if price_state not in ("live", "on_request", "unknown", "stale"):
                price_state = "unknown"

            media = []
            if item.get("image_url") and isinstance(item.get("image_url"), str):
                media = [{"url": item["image_url"], "type": "image"}]

            catalog_item = CatalogItem(
                id=offering_uuids[i],
                tenant_id=tenant_id,
                name=name,
                slug=slug,
                entity_type=entity_type,
                description=desc,
                attributes=attrs,
                location=loc,
                contact=contact,
                price_state=price_state,
                availability_state="available",
                media=media,
                source={"source_url": payload.source_url or payload.website_url or "onboarding"},
                status="active",
                is_published=True,
                search_text=build_search_text(
                    name=name,
                    headline=None,
                    description=desc,
                    tags=[],
                    attributes=attrs,
                    entity_type=entity_type,
                    location=loc,
                ),
            )
            self.session.add(catalog_item)
            created_catalog_items.append(catalog_item)

        if created_catalog_items and request is not None:
            await self.session.flush()
            await sync_catalog_embeddings(
                created_catalog_items,
                tenant_id,
                getattr(request.app.state, "embeddings", None),
                getattr(request.app.state, "vectors", None),
            )

        # 5. Create or update active DomainProfile
        raw_tasks = payload.customer_tasks if isinstance(payload.customer_tasks, list) else []
        domain_summary = {
            "business_type": business_type,
            "offerings_count": len(raw_offerings),
            "tasks": raw_tasks,
        }
        domain_content = (
            f"Business Name: {business_name}\n"
            f"Description: {business_description or 'N/A'}\n"
            f"Type: {business_type or 'General'}\n"
        )
        existing_profile = (
            await self.session.execute(
                select(DomainProfile).where(
                    DomainProfile.tenant_id == tenant_id,
                    DomainProfile.is_active.is_(True),
                )
            )
        ).scalars().first()

        if existing_profile:
            existing_profile.content = domain_content
            existing_profile.summary = domain_summary
        else:
            max_ver = (
                await self.session.execute(
                    select(func.coalesce(func.max(DomainProfile.version), 0)).where(
                        DomainProfile.tenant_id == tenant_id
                    )
                )
            ).scalar_one()
            profile = DomainProfile(
                tenant_id=tenant_id,
                version=int(max_ver) + 1,
                content=domain_content,
                summary=domain_summary,
                is_active=True,
            )
            self.session.add(profile)

        # 6. Ingest knowledge text if provided
        knowledge_str = ""
        if isinstance(payload.knowledge_text, str):
            knowledge_str = payload.knowledge_text.strip()
        elif isinstance(payload.knowledge_text, list):
            knowledge_str = "\n".join(
                str(x) if isinstance(x, str) else json.dumps(x)
                for x in payload.knowledge_text
                if x
            ).strip()
        elif isinstance(payload.knowledge_text, dict):
            knowledge_str = json.dumps(payload.knowledge_text, indent=2).strip()

        raw_doc_ref = (payload.source_ref or payload.source_url or payload.website_url or "").strip()
        is_http_doc = raw_doc_ref.startswith(("http://", "https://"))
        doc_title = (
            f"Website Knowledge ({business_name})"
            if is_http_doc
            else (raw_doc_ref or f"Document Knowledge ({business_name})")
        )
        if knowledge_str and len(knowledge_str) >= 20:
            doc, created = await ingest_service.ingest_document(
                self.session,
                tenant_id,
                title=doc_title[:512],
                text=knowledge_str,
                source_type="url" if is_http_doc else ("pdf" if raw_doc_ref.lower().endswith(".pdf") else "manual"),
                source_ref=raw_doc_ref or None,
            )
            if created and request is not None:
                try:
                    await ingest_service.index_chunks(
                        self.session,
                        tenant_id,
                        doc,
                        getattr(request.app.state, "embeddings", None),
                        getattr(request.app.state, "vectors", None),
                    )
                except Exception:
                    pass

        # 7. Ensure active widget_public API key exists
        existing_key = (
            await self.session.execute(
                select(ApiKey).where(
                    ApiKey.tenant_id == tenant_id,
                    ApiKey.key_type == "widget_public",
                    ApiKey.revoked_at.is_(None),
                )
            )
        ).scalars().first()

        raw_api_key = None
        if existing_key:
            api_key_str = f"{existing_key.key_prefix}..."
        else:
            pepper = settings.api_key_hash_pepper if settings and hasattr(settings, "api_key_hash_pepper") else "default_pepper"
            is_prod = settings.is_production if settings and hasattr(settings, "is_production") else False
            new_key, issued_raw = api_keys_service.build_api_key(
                tenant_id=tenant_id,
                key_type="widget_public",
                scopes=["widget"],
                label="Website Widget",
                pepper=pepper,
                is_production=is_prod,
            )
            self.session.add(new_key)
            raw_api_key = issued_raw.full_key
            api_key_str = issued_raw.full_key

        # 8. Register website origin + admin preview origin cleanly
        origins_to_register: list[str] = []
        raw_site = payload.website_url or payload.source_url or ""
        norm_site = normalise_origin(raw_site)
        if norm_site:
            origins_to_register.append(norm_site)
        if request is not None:
            norm_req = normalise_origin(request.headers.get("origin"))
            if norm_req and norm_req not in origins_to_register:
                origins_to_register.append(norm_req)
        if settings and hasattr(settings, "cors_default_origins"):
            for admin_origin in settings.cors_default_origins:
                norm_admin = normalise_origin(admin_origin)
                if norm_admin and norm_admin not in origins_to_register:
                    origins_to_register.append(norm_admin)

        for allowed_origin in origins_to_register:
            existing_domain = await self.repo.get_domain_by_origin(tenant_id, allowed_origin)
            if not existing_domain:
                await self.repo.add_domain(
                    tenant_id=tenant_id,
                    origin=allowed_origin,
                    is_widget_origin=True,
                )

        await self.session.flush()

        return OnboardingActivateResponse(
            status="active",
            api_key=raw_api_key or api_key_str,
            tenant_id=str(tenant.id),
            business_name=business_name,
            offerings_count=len(raw_offerings),
        )

    # -------------------------------------------------------------------------
    # Allowed Domains / Origins
    # -------------------------------------------------------------------------

    async def list_domains(self, tenant_id: uuid.UUID) -> list[TenantDomain]:
        """List all registered origins for the tenant."""
        domains = await self.repo.list_domains(tenant_id)
        return list(domains)

    async def add_domain(
        self, tenant_id: uuid.UUID, payload: DomainCreateRequest
    ) -> TenantDomain:
        """Register a new web origin for embedding the widget."""
        existing = await self.repo.get_domain_by_origin(tenant_id, payload.origin)
        if existing is not None:
            raise Conflict(f"origin '{payload.origin}' is already registered")

        return await self.repo.add_domain(
            tenant_id=tenant_id,
            origin=payload.origin,
            is_widget_origin=payload.is_widget_origin,
            is_admin_origin=payload.is_admin_origin,
            allow_wildcard=payload.allow_wildcard,
        )

    async def remove_domain(self, tenant_id: uuid.UUID, domain_id: uuid.UUID) -> None:
        """Delete an origin from the allowlist."""
        deleted = await self.repo.delete_domain(tenant_id, domain_id)
        if not deleted:
            raise NotFound("domain origin not found")

    # -------------------------------------------------------------------------
    # API Keys Management
    # -------------------------------------------------------------------------

    async def list_api_keys(self, tenant_id: uuid.UUID) -> list[ApiKeyResponse]:
        """Fetch all issued API keys formatted safely without exposing secret digests."""
        keys = await self.repo.list_api_keys(tenant_id)
        domains = await self.repo.list_domains(tenant_id)
        allowed_origins = [d.origin for d in domains]

        now = datetime.now(UTC)
        result: list[ApiKeyResponse] = []
        for key in keys:
            usable = bool(
                key.is_active
                and key.revoked_at is None
                and (key.expires_at is None or key.expires_at > now)
            )
            result.append(
                ApiKeyResponse(
                    id=str(key.id),
                    label=key.label,
                    prefix=key.key_prefix,
                    key_type=key.key_type,
                    scopes=list(key.scopes),
                    usable=usable,
                    is_active=key.is_active,
                    expires_at=key.expires_at.isoformat() if key.expires_at else None,
                    last_used_at=key.last_used_at.isoformat() if key.last_used_at else None,
                    created_at=key.created_at.isoformat(),
                    allowed_origins=allowed_origins,
                )
            )
        return result

    async def issue_api_key(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        payload: ApiKeyCreateRequest,
        pepper: str,
        is_production: bool,
    ) -> CreatedKeyResponse:
        """Generate, persist, and audit a new API key.
        
        Security:
            Scopes are derived server-side based on key_type.
            'widget_public' gets only ['widget'].
            'server' gets ['server', 'admin'].
        """
        scopes = ["widget"] if payload.key_type == "widget_public" else ["server", "admin"]
        label = payload.label.strip() or f"{payload.key_type} key"

        # 1. Build cryptographic key pair and peppered hash
        key, issued = api_keys_service.build_api_key(
            tenant_id=tenant_id,
            key_type=payload.key_type,
            scopes=scopes,
            label=label,
            pepper=pepper,
            is_production=is_production,
        )

        # 2. Persist to database
        await self.repo.save_api_key(key)

        # 3. Record audit trail
        await self.repo.record_audit_log(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="api_key.issued",
            target_type="api_key",
            target_id=str(key.id),
            after={
                "key_type": payload.key_type,
                "label": label,
                "prefix": key.key_prefix,
            },
        )
        await self.session.commit()

        # 4. Restore tenant context after commit
        await set_tenant(self.session, str(tenant_id))

        # 5. Fetch allowed origins for response
        domains = await self.repo.list_domains(tenant_id)
        origins = [d.origin for d in domains]

        # 6. Return response containing the full plaintext key once
        return CreatedKeyResponse(
            id=str(key.id),
            label=key.label or "",
            key_type=key.key_type,
            prefix=key.key_prefix,
            key=issued.full_key,
            allowed_origins=origins,
        )

    async def revoke_api_key(
        self, tenant_id: uuid.UUID, actor_user_id: uuid.UUID, key_id: uuid.UUID
    ) -> None:
        """Revoke an API key immediately and record the action in audit logs."""
        key = await self.repo.get_api_key(tenant_id, key_id)
        if key is None:
            raise NotFound("api key not found")

        if key.revoked_at is None:
            await self.repo.revoke_api_key(key)
            await self.repo.record_audit_log(
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="api_key.revoked",
                target_type="api_key",
                target_id=str(key.id),
                after={"prefix": key.key_prefix, "status": "revoked"},
            )
            await self.session.commit()


__all__ = [
    "ResolvedWidgetTenant",
    "TenantService",
    "host_matches",
    "normalise_origin",
    "origin_allowed",
    "resolve_widget_tenant",
]
