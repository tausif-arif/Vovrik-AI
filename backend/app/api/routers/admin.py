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
from typing import Any, Literal

from fastapi import APIRouter, Query, Request, UploadFile, File, Form, HTTPException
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


# NOTE: Overview, Content Gaps, Usage, Traces, and Outcomes have moved to app.features.analytics.routes.



# NOTE: Knowledge ingestion and deletion endpoints have moved to `app.features.knowledge.routes`.



# NOTE: Agent settings (GET /agent, PUT /agent) have moved to app.features.tenants.routes.


class PlaygroundRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str = Field(min_length=1, max_length=4000)
    # Optional: keep testing in the same thread so follow-ups have context.
    conversation_id: str | None = None
    offering_context: dict[str, Any] | None = None
    product_context: dict[str, Any] | None = None
    card_context: dict[str, Any] | None = None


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
    
    initial_tool_results = []
    offering_ctx = payload.offering_context or payload.product_context or payload.card_context
    if offering_ctx and isinstance(offering_ctx, dict):
        initial_tool_results.append({
            "tool": "search_catalog",
            "result": [offering_ctx]
        })

    initial_state = {
        "tenant_id": str(tenant.id),
        "session_id": f"playground-{conversation_id}",
        "tenant_config": settings_dict,
        "messages": lc_messages,
        "memory": MemorySummary(),
        "understanding": None,
        "tool_results": initial_tool_results,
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
    import httpx
    import re
    import json
    import asyncio
    from urllib.parse import urljoin, urlparse
    from app.llm.base import Message
    


    async def fetch_and_clean(client: httpx.AsyncClient, url: str) -> tuple[str, list[str]]:
        try:
            resp = await client.get(url, follow_redirects=True)
            resp.raise_for_status()
            html = resp.text
            
            # Extract image URLs
            extracted_imgs = []
            img_sources = re.findall(r'<img[^>]+(?:src|data-src)=[\'"]([^\'"]+)[\'"]', html, flags=re.IGNORECASE)
            og_images = re.findall(r'<meta[^>]+property=[\'"]og:image[\'"][^>]+content=[\'"]([^\'"]+)[\'"]', html, flags=re.IGNORECASE)
            for src in (og_images + img_sources):
                abs_src = urljoin(url, src)
                if any(ext in abs_src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', '.svg']) and not any(skip in abs_src.lower() for skip in ['logo', 'icon', 'pixel', 'spinner', 'badge', 'tracking']):
                    if abs_src not in extracted_imgs:
                        extracted_imgs.append(abs_src)

            text = re.sub(r'<(script|style).*?>.*?</\1>', ' ', html, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r'<[^>]+>', ' ', text)
            clean_text = re.sub(r'\s+', ' ', text).strip()
            return clean_text, extracted_imgs[:8]
        except Exception:
            return "", []

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            # 1. Fetch homepage
            home_text, all_found_images = await fetch_and_clean(client, payload.url)
            all_text = f"HOMEPAGE:\n{home_text}\n\n"
            
            # 2. Sitemap XML crawling (tries sitemap.xml, sitemap_index.xml, and sub-sitemaps)
            parsed = urlparse(payload.url)
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            candidate_sitemaps = [
                urljoin(base_url, "/sitemap.xml"),
                urljoin(base_url, "/sitemap_index.xml"),
                urljoin(base_url, "/wp-sitemap.xml"),
            ]
            
            urls = []
            for sm_url in candidate_sitemaps:
                try:
                    sm_resp = await client.get(sm_url)
                    if sm_resp.status_code == 200:
                        # Extract image locs from sitemap
                        sitemap_imgs = re.findall(r'<image:loc>(.*?)</image:loc>', sm_resp.text, flags=re.IGNORECASE)
                        for img in sitemap_imgs:
                            if img not in all_found_images:
                                all_found_images.append(img)

                        found_locs = re.findall(r'<loc>(.*?)</loc>', sm_resp.text)
                        # Check if any sub-sitemaps exist (e.g., product-sitemap.xml)
                        sub_sitemaps = [loc for loc in found_locs if loc.endswith('.xml') and any(k in loc.lower() for k in ['product', 'page', 'post', 'service', 'item'])]
                        if sub_sitemaps:
                            try:
                                sub_resp = await client.get(sub_sitemaps[0])
                                if sub_resp.status_code == 200:
                                    sub_locs = re.findall(r'<loc>(.*?)</loc>', sub_resp.text)
                                    found_locs.extend(sub_locs)
                            except Exception:
                                pass

                        urls.extend(found_locs)
                        if urls:
                            break
                except Exception:
                    continue

            if not urls:
                # Fallback to extracting hrefs from homepage HTML
                try:
                    resp = await client.get(payload.url, follow_redirects=True)
                    hrefs = re.findall(r'href=[\'"](.*?)[\'"]', resp.text)
                    for h in hrefs:
                        if h.startswith('/'):
                            urls.append(urljoin(base_url, h))
                        elif h.startswith(base_url):
                            urls.append(h)
                except Exception:
                    urls = []

            # Prioritize high value pages
            priority_keywords = ['product', 'service', 'offering', 'tmt', 'steel', 'about', 'catalog', 'pricing', 'contact', 'spec']
            selected_urls = []
            for u in urls:
                if u == payload.url or u == base_url or u == base_url + "/": continue
                lower_u = u.lower()
                if any(k in lower_u for k in priority_keywords):
                    if u not in selected_urls:
                        selected_urls.append(u)
                if len(selected_urls) >= 5:
                    break
            
            if selected_urls:
                results = await asyncio.gather(*[fetch_and_clean(client, u) for u in selected_urls])
                for u, (text, page_imgs) in zip(selected_urls, results):
                    for img in page_imgs:
                        if img not in all_found_images:
                            all_found_images.append(img)
                    if text:
                        all_text += f"PAGE ({u}):\n{text[:20000]}\n\n"

            # Pass images info to LLM
            image_context = ""
            if all_found_images:
                image_context = "\nIMAGES FOUND ON WEBSITE (use the most relevant URL for offerings if applicable):\n" + "\n".join(all_found_images[:15])

            final_text = (all_text + image_context)[:120000]
            
        system_instruction = (
            "You are an expert AI architect. Extract a dynamic business ontology from the website text. "
            "Do NOT assume a standard industry schema (like 'tourism' or 'ecommerce'). Discover the actual model from the text.\n"
            "Extract into a valid JSON object with:\n"
            "- 'business_name': The official name of the business detected from the text.\n"
            "- 'business_description': A concise 1-2 sentence description of what the business does and who it serves.\n"
            "- 'business_type': Generically inferred business domain (e.g. 'Steel & TMT Bar Manufacturing', 'Boutique Hotel & Tours', 'Specialty Medical Clinic').\n"
            "- 'locations': Array of locations/cities where the business operates.\n"
            "- 'offerings': Array of objects representing what the business provides. Each object must have 'name', 'type', 'description', 'image_url' (use a real image URL from the website if matched, otherwise null), and 'attributes' (dictionary of dynamic key-value pairs inferred from text, e.g. {'grade': '600 HCR', 'strength': 'High'}).\n"
            "- 'customer_tasks': Array of objects representing what visitors are likely trying to accomplish, e.g. [{'name': 'Request Quote', 'description': 'Inquire about bulk pricing', 'required_slots': ['product_name', 'quantity']}].\n"
            "- 'required_information': Dictionary mapping each task name to an array of required fields.\n"
            "- 'actions': Array of supported actions (e.g. [{'type': 'whatsapp', 'label': 'WhatsApp Sales', 'value': '+1234567890'}, {'type': 'form', 'label': 'Request Quote', 'value': '/quote'}]). Do not invent unsupported actions.\n"
            "- 'capabilities': Array of 2-4 dynamic capability cards describing what the AI agent can help visitors with.\n"
            "- 'potential_issues': Array of detected data gaps or warnings (e.g. ['Live pricing not found on website — agent will route requests to WhatsApp']).\n"
            "- 'knowledge': Detailed factual knowledge extracted from the text that an AI agent can use to answer questions.\n"
            "- 'greeting': A short, mature, professional human-like greeting for the AI agent (e.g. 'Hello, welcome to [Business Name]. How can I assist you today?'). Keep under 12 words.\n"
            "- 'chips': Array of 3-5 short phrases for quick action suggestion chips (e.g., ['Request Quote', 'View Products', 'Find Dealer']).\n"
            "Respond ONLY with a valid JSON object."
        )

        messages = [
            Message(role="system", content=system_instruction),
            Message(role="user", content=f"Website Text Data:\n{final_text}")
        ]
        
        result = await llm.complete(messages, tier=payload.tier, purpose="general", json_mode=True)
        data = json.loads(result.text)

        raw_offerings = data.get("offerings", [])
        clean_offerings = []
        b_type = data.get("business_type", "Business")
        
        for i, item in enumerate(raw_offerings):
            img_url = item.get("image_url")
            if not (img_url and isinstance(img_url, str) and img_url.startswith("http")):
                # Check if there is a matching image from the website
                img_url = all_found_images[i] if i < len(all_found_images) else None
            
            clean_offerings.append({
                "name": item.get("name", f"Offering {i+1}"),
                "type": item.get("type", "Product"),
                "description": item.get("description", ""),
                "image_url": img_url,
                "attributes": item.get("attributes", {}),
                "price_state": item.get("price_state", "on_request"),
            })

        crawled_pages = [{"path": "/", "url": payload.url, "status": "indexed"}]
        for u in selected_urls:
            p = urlparse(u).path or "/"
            crawled_pages.append({"path": p, "url": u, "status": "indexed"})

        return {
            "business_name": data.get("business_name", urlparse(payload.url).netloc.split(":")[0]),
            "business_description": data.get("business_description", "Could not determine business summary."),
            "business_type": b_type,
            "locations": data.get("locations", []),
            "offerings": clean_offerings,
            "customer_tasks": data.get("customer_tasks", []),
            "required_information": data.get("required_information", {}),
            "actions": data.get("actions", []),
            "capabilities": data.get("capabilities", []),
            "potential_issues": data.get("potential_issues", []),
            "crawled_pages": crawled_pages,
            "knowledge": data.get("knowledge", ""),
            "greeting": data.get("greeting", "Hello, how can I help you today?"),
            "chips": data.get("chips", ["Request Quote", "View Products"]),
        }
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not crawl or extract data from {payload.url}: {str(e)}",
        )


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
            
        system_instruction = (
            "You are an expert AI architect. Extract a dynamic business ontology from the document text. "
            "Do NOT assume a standard industry schema (like 'tourism' or 'ecommerce'). Discover the actual model from the text.\n"
            "Extract into a valid JSON object with:\n"
            "- 'business_name': The official name of the business detected from the document.\n"
            "- 'business_description': A concise 1-2 sentence description of what the business does and who it serves.\n"
            "- 'business_type': Generically inferred business domain (e.g. 'Boutique Hotel & Tours', 'Steel Manufacturing', 'Specialty Medical Clinic').\n"
            "- 'locations': Array of locations/cities where the business operates.\n"
            "- 'offerings': Array of objects representing what the business provides. Each object must have 'name', 'type', 'description', and 'attributes' (dictionary of dynamic key-value pairs inferred from text).\n"
            "- 'customer_tasks': Array of objects representing what visitors are likely trying to accomplish, e.g. [{'name': 'Inquire about pricing', 'description': 'Ask for product pricing', 'required_slots': ['product_name', 'quantity']}].\n"
            "- 'required_information': Dictionary mapping each task name to an array of required fields.\n"
            "- 'actions': Array of supported actions (e.g. [{'type': 'whatsapp', 'label': 'WhatsApp Sales', 'value': '+1234567890'}, {'type': 'form', 'label': 'Request Quote', 'value': '/quote'}]).\n"
            "- 'capabilities': Array of 2-4 dynamic capability cards describing what the AI agent can help visitors with, e.g. [{'title': 'Product Catalog Search', 'description': 'Searches and filters product specifications', 'data_source': 'Document', 'action': 'Inquiry'}].\n"
            "- 'potential_issues': Array of detected data gaps or warnings.\n"
            "- 'knowledge': Detailed factual knowledge extracted from the text that an AI agent can use to answer questions.\n"
            "- 'greeting': A short, mature, professional human-like greeting for the AI agent. Keep under 12 words.\n"
            "- 'chips': Array of 3-4 short phrases for quick action suggestion chips.\n"
            "Respond ONLY with a valid JSON object."
        )

        messages = [
            Message(role="system", content=system_instruction),
            Message(role="user", content=f"Text: {text}")
        ]
        
        result = await llm.complete(messages, tier=tier, purpose="general", json_mode=True)
        data = json.loads(result.text)
        return {
            "business_name": data.get("business_name", file.filename or "Uploaded Business"),
            "business_description": data.get("business_description", "Could not determine business summary."),
            "business_type": data.get("business_type", "General Business"),
            "locations": data.get("locations", []),
            "offerings": data.get("offerings", []),
            "customer_tasks": data.get("customer_tasks", []),
            "required_information": data.get("required_information", {}),
            "actions": data.get("actions", []),
            "capabilities": data.get("capabilities", []),
            "potential_issues": data.get("potential_issues", []),
            "crawled_pages": [{"path": file.filename or "uploaded_doc", "url": file.filename or "doc", "status": "indexed"}],
            "knowledge": data.get("knowledge", ""),
            "greeting": data.get("greeting", "Hello, how can I help you today?"),
            "chips": data.get("chips", ["Ask a Question"]),
            "extracted_text": text
        }
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not process document: {str(e)}",
        )


# NOTE: Onboarding activation (POST /onboarding/activate) has moved to app.features.tenants.routes.




# NOTE: Insights (/insights) has moved to app.features.analytics.routes.
