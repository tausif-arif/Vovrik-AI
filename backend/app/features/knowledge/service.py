"""Business logic and workflow orchestration for the knowledge domain.

Coordinates:
1. Document text ingestion, sentence-level chunking, and deduplication.
2. Multimodal file processing (PDF, CSV, TSV, TXT, HTML, JSON).
3. Hybrid vector synchronization with Pinecone (falls back gracefully to Postgres full-text search).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import uuid
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, ValidationFailed
from app.features.knowledge.models import KnowledgeDocument
from app.features.knowledge.repository import KnowledgeRepository
from app.features.knowledge.schemas import (
    ChunkResponse,
    DocumentCreateRequest,
    DocumentResponse,
    IngestResultResponse,
)
from app.llm.base import Message as LLMMessage
from app.llm.router import LLMRouter
from app.services.documents import extract
from app.services.ingest import chunk_text


EXTRACTION_CHAR_BUDGET = 14_000
EXTRACTION_RETRY_CHAR_BUDGET = 7_000
KNOWLEDGE_MAX_CHARS = 45_000


def _build_budgeted_prompt_text(
    sections: list[tuple[str, str]],
    *,
    budget: int = EXTRACTION_CHAR_BUDGET,
    extra_footer: str = "",
) -> str:
    """Allocate prompt characters evenly across homepage and crawled sub-pages."""
    non_empty = [(label, text) for label, text in sections if text]
    if not non_empty:
        return extra_footer[:budget]
    footer_len = len(extra_footer)
    header_overhead = sum(len(label) + 4 for label, _ in non_empty)
    available = max(600, budget - footer_len - header_overhead)
    total_shares = len(non_empty) + (1 if len(non_empty) > 1 else 0)
    unit = max(300, available // total_shares)

    parts: list[str] = []
    used = 0
    for idx, (label, text) in enumerate(non_empty):
        shares = 2 if idx == 0 and len(non_empty) > 1 else 1
        remaining = available - used
        if remaining <= 100:
            break
        take = min(len(text), unit * shares, remaining)
        parts.append(f"{label}:\n{text[:take]}")
        used += take
    return ("\n\n".join(parts) + extra_footer)[:budget]


async def _extract_ontology_with_budget(
    llm: LLMRouter | None,
    system_instruction: str,
    sections: list[tuple[str, str]],
    *,
    tier: str,
    extra_footer: str = "",
) -> dict[str, Any]:
    """Run structured ontology extraction within provider TPM limits, retrying smaller on 413."""
    if llm is None:
        return {}

    attempts = [
        (tier, EXTRACTION_CHAR_BUDGET),
        ("fast", EXTRACTION_RETRY_CHAR_BUDGET),
    ]
    for attempt_tier, char_budget in attempts:
        prompt_text = _build_budgeted_prompt_text(
            sections, budget=char_budget, extra_footer=extra_footer
        )
        messages = [
            LLMMessage(role="system", content=system_instruction),
            LLMMessage(role="user", content=f"Source Text:\n{prompt_text}"),
        ]
        try:
            result = await llm.complete(
                messages,
                tier=attempt_tier,
                purpose="general",
                json_mode=True,
                max_tokens=1600,
            )
            return result.json()
        except Exception:
            continue
    return {}


def calculate_checksum(text: str) -> str:
    """Compute SHA-256 hex digest for document idempotency."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class KnowledgeService:
    """Coordinates business operations for knowledge documents and chunks."""

    def __init__(
        self, session: AsyncSession, repo: KnowledgeRepository | None = None
    ) -> None:
        self.session = session
        self.repo = repo or KnowledgeRepository(session)

    # -------------------------------------------------------------------------
    # Document Retrieval
    # -------------------------------------------------------------------------

    async def list_documents(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DocumentResponse]:
        """Fetch all knowledge documents for a tenant, including chunk stats."""
        rows = await self.repo.list_documents(
            tenant_id=tenant_id, status=status, limit=limit, offset=offset
        )
        return [
            DocumentResponse(
                id=str(doc.id),
                title=doc.title,
                source_type=doc.source_type,
                source_ref=doc.source_ref,
                raw_text=doc.raw_text,
                status=doc.status,
                checksum=doc.checksum,
                chunks=total_chunks,
                indexed=indexed_chunks,
                created_at=doc.created_at,
            )
            for doc, total_chunks, indexed_chunks in rows
        ]

    async def get_document(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID
    ) -> DocumentResponse:
        """Fetch an individual knowledge document with chunk counts."""
        doc = await self.repo.get_document(tenant_id, document_id)
        if doc is None:
            raise NotFound("knowledge_document", str(document_id))

        chunks = await self.repo.get_document_chunks(tenant_id, document_id)
        total_chunks = len(chunks)
        indexed_chunks = sum(1 for c in chunks if c.embedding_state == "indexed")
        full_text = doc.raw_text or "\n\n".join(c.content for c in chunks)

        return DocumentResponse(
            id=str(doc.id),
            title=doc.title,
            source_type=doc.source_type,
            source_ref=doc.source_ref,
            raw_text=full_text,
            status=doc.status,
            checksum=doc.checksum,
            chunks=total_chunks,
            indexed=indexed_chunks,
            created_at=doc.created_at,
        )

    # -------------------------------------------------------------------------
    # Chunk Retrieval
    # -------------------------------------------------------------------------

    async def list_chunks(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[ChunkResponse]:
        """Fetch text chunks, optionally filtered by parent document."""
        chunks = await self.repo.list_chunks(
            tenant_id=tenant_id, document_id=document_id, limit=limit, offset=offset
        )
        return [
            ChunkResponse(
                id=str(c.id),
                document_id=str(c.document_id),
                ordinal=c.ordinal,
                content=c.content,
                embedding_state=c.embedding_state,
                embedding_version=c.embedding_version,
                token_count=c.token_count,
                created_at=c.created_at,
            )
            for c in chunks
        ]

    # -------------------------------------------------------------------------
    # Document Ingestion & Vector Indexing
    # -------------------------------------------------------------------------

    async def ingest_text(
        self,
        tenant_id: uuid.UUID,
        title: str,
        text: str,
        source_type: str = "manual",
        source_ref: str | None = None,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> IngestResultResponse:
        """Ingest text into the knowledge base, split into sentence chunks, and index vectors.
        
        Idempotent: If a document with the exact same content exists, returns without re-chunking.
        """
        clean_text = text.strip()
        if len(clean_text) < 20:
            raise ValidationFailed("Document text must contain at least 20 characters.")

        digest = calculate_checksum(clean_text)

        # 1. Check idempotency
        existing = await self.repo.get_document_by_checksum(tenant_id, digest)
        if existing is not None:
            return IngestResultResponse(
                id=str(existing.id),
                title=existing.title,
                created=False,
                chunks_indexed=0,
                note="Document content already exists in the knowledge base.",
            )

        # 2. Persist Document record
        document = await self.repo.create_document(
            tenant_id=tenant_id,
            title=title.strip()[:512],
            text=clean_text,
            source_type=source_type,
            source_ref=source_ref,
            checksum=digest,
        )

        # 3. Partition text into sentence chunks
        raw_chunks = chunk_text(clean_text)
        chunks_data = [(c.ordinal, c.content) for c in raw_chunks]
        created_chunks = await self.repo.create_chunks(tenant_id, document.id, chunks_data)

        # 4. Vector store indexing
        indexed_count = 0
        indexing_note = "stored and full-text searchable in PostgreSQL"

        if embeddings is not None and vectors is not None and created_chunks:
            try:
                # Remove prior revision vectors if any
                await vectors.delete_document(str(tenant_id), str(document.id))

                # Embed chunk text
                embedded = await embeddings.embed(
                    [chunk.content for chunk in created_chunks], input_type="passage"
                )

                # Upsert into Pinecone
                vector_tuples = [
                    (
                        str(chunk.id),
                        item.vector,
                        {
                            "chunk_id": str(chunk.id),
                            "document_id": str(document.id),
                            "tenant_id": str(tenant_id),
                            "ordinal": str(chunk.ordinal),
                        },
                    )
                    for chunk, item in zip(created_chunks, embedded, strict=True)
                ]
                await vectors.upsert(str(tenant_id), vector_tuples)

                # Update database states
                chunk_ids = [chunk.id for chunk in created_chunks]
                await self.repo.mark_chunks_indexed(chunk_ids, embedding_version=1)
                indexed_count = len(created_chunks)
                indexing_note = f"indexed {indexed_count} chunks for semantic search"
            except Exception:
                # Fallback gracefully to Postgres full-text search
                indexing_note = "stored in PostgreSQL; vector index is temporarily offline"

        return IngestResultResponse(
            id=str(document.id),
            title=document.title,
            created=True,
            chunks_indexed=indexed_count,
            note=indexing_note,
        )

    async def ingest_file(
        self,
        tenant_id: uuid.UUID,
        filename: str,
        file_bytes: bytes,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> IngestResultResponse:
        """Parse an uploaded document file (PDF, CSV, TXT, HTML, JSON) and ingest it."""
        extracted = extract(filename, file_bytes)
        return await self.ingest_text(
            tenant_id=tenant_id,
            title=extracted.title or filename,
            text=extracted.text,
            source_type=extracted.source_type,
            source_ref=filename,
            embeddings=embeddings,
            vectors=vectors,
        )

    async def update_document(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
        *,
        title: str | None = None,
        text: str,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> DocumentResponse:
        """Update document text/title, re-chunk, and re-index vectors."""
        document = await self.repo.get_document(tenant_id, document_id)
        if document is None:
            raise NotFound("knowledge_document", str(document_id))

        clean_text = text.strip()
        if len(clean_text) < 10:
            raise ValidationFailed("Document text must contain at least 10 characters.")

        if title is not None and title.strip():
            document.title = title.strip()[:512]
        document.raw_text = clean_text
        document.checksum = calculate_checksum(clean_text)

        if vectors is not None:
            try:
                await vectors.delete_document(str(tenant_id), str(document_id))
            except Exception:
                pass

        await self.repo.delete_document_chunks(tenant_id, document_id)
        raw_chunks = chunk_text(clean_text)
        chunks_data = [(c.ordinal, c.content) for c in raw_chunks]
        created_chunks = await self.repo.create_chunks(tenant_id, document.id, chunks_data)

        if embeddings is not None and vectors is not None and created_chunks:
            try:
                embedded = await embeddings.embed(
                    [chunk.content for chunk in created_chunks], input_type="passage"
                )
                vector_tuples = [
                    (
                        str(chunk.id),
                        item.vector,
                        {
                            "chunk_id": str(chunk.id),
                            "document_id": str(document.id),
                            "tenant_id": str(tenant_id),
                            "ordinal": str(chunk.ordinal),
                        },
                    )
                    for chunk, item in zip(created_chunks, embedded, strict=True)
                ]
                await vectors.upsert(str(tenant_id), vector_tuples)
                await self.repo.mark_chunks_indexed(
                    [chunk.id for chunk in created_chunks], embedding_version=1
                )
            except Exception:
                pass

        await self.session.flush()
        return await self.get_document(tenant_id, document_id)

    async def delete_document(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
        vectors: Any | None = None,
    ) -> None:
        """Delete a knowledge document and purge its corresponding Pinecone vectors."""
        document = await self.repo.get_document(tenant_id, document_id)
        if document is None:
            raise NotFound("knowledge_document", str(document_id))

        if vectors is not None:
            try:
                await vectors.delete_document(str(tenant_id), str(document_id))
            except Exception:
                pass

        await self.repo.delete_document(document)

    # -------------------------------------------------------------------------
    # Website Crawling & Multimodal Document Extraction
    # -------------------------------------------------------------------------

    async def crawl_and_extract(
        self, url: str, tier: str = "fast", llm: LLMRouter | None = None
    ) -> dict[str, Any]:
        """Crawl a website and use LLM to extract business info and knowledge."""
        def _extract_colors_from_markup(markup: str) -> list[str]:
            found: list[str] = []
            meta_theme = re.search(
                r'<meta[^>]+name=[\'"](?:theme-color|msapplication-TileColor)[\'"][^>]+content=[\'"](#[0-9a-fA-F]{6})[\'"]',
                markup,
                flags=re.IGNORECASE,
            )
            if meta_theme:
                found.append(meta_theme.group(1).lower())
            css_vars = re.findall(
                r'--(?:primary|brand|accent|theme)(?:-[a-z0-9-]+)?\s*:\s*(#[0-9a-fA-F]{6})\b',
                markup,
                flags=re.IGNORECASE,
            )
            for c in css_vars:
                hc = c.lower()
                if hc not in found:
                    found.append(hc)
            return found

        async def fetch_and_clean(
            client: httpx.AsyncClient, target_url: str, *, inspect_css: bool = False
        ) -> tuple[str, list[str], list[str]]:
            try:
                resp = await client.get(target_url, follow_redirects=True)
                resp.raise_for_status()
                html = resp.text

                extracted_imgs: list[str] = []
                img_sources = re.findall(r'<img[^>]+(?:src|data-src)=[\'"]([^\'"]+)[\'"]', html, flags=re.IGNORECASE)
                og_images = re.findall(r'<meta[^>]+property=[\'"]og:image[\'"][^>]+content=[\'"]([^\'"]+)[\'"]', html, flags=re.IGNORECASE)
                for src in (og_images + img_sources):
                    abs_src = urljoin(target_url, src)
                    if any(ext in abs_src.lower() for ext in [".jpg", ".jpeg", ".png", ".webp", ".svg"]) and not any(skip in abs_src.lower() for skip in ["logo", "icon", "pixel", "spinner", "badge", "tracking"]):
                        if abs_src not in extracted_imgs:
                            extracted_imgs.append(abs_src)

                def _preserve_link(match: re.Match[str]) -> str:
                    href = (match.group(1) or "").strip()
                    label = re.sub(r"<[^>]+>", " ", match.group(2) or "")
                    label = re.sub(r"\s+", " ", label).strip()
                    if not label or not href or href.startswith(("#", "javascript:")):
                        return label
                    abs_href = urljoin(target_url, href)
                    if any(abs_href.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".svg", ".css", ".js")):
                        return label
                    return f"{label} ({abs_href})"

                page_colors = _extract_colors_from_markup(html)
                if inspect_css and not page_colors:
                    css_match = re.search(
                        r'<link[^>]+rel=[\'"]stylesheet[\'"][^>]+href=[\'"]([^\'"]+)[\'"]',
                        html,
                        flags=re.IGNORECASE,
                    )
                    if css_match:
                        try:
                            css_resp = await client.get(urljoin(target_url, css_match.group(1)), follow_redirects=True)
                            if css_resp.status_code == 200:
                                page_colors.extend(_extract_colors_from_markup(css_resp.text[:150_000]))
                        except Exception:
                            pass

                text = re.sub(r"<(script|style).*?>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
                text = re.sub(
                    r'<a[^>]+href=[\'"]([^\'"]+)[\'"][^>]*>(.*?)</a>',
                    _preserve_link,
                    text,
                    flags=re.DOTALL | re.IGNORECASE,
                )
                text = re.sub(r"<[^>]+>", " ", text)
                clean_text = re.sub(r"\s+", " ", text).strip()
                return clean_text, extracted_imgs[:8], page_colors
            except Exception:
                return "", [], []

        detected_color_candidates: list[str] = []
        page_sections: list[tuple[str, str]] = []
        async with httpx.AsyncClient(timeout=15.0) as client:
            home_text, all_found_images, home_colors = await fetch_and_clean(
                client, url, inspect_css=True
            )
            for hc in home_colors:
                if hc not in detected_color_candidates:
                    detected_color_candidates.append(hc)
            if home_text:
                page_sections.append(("HOMEPAGE", home_text[:15000]))

            parsed = urlparse(url)
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            candidate_sitemaps = [
                urljoin(base_url, "/sitemap.xml"),
                urljoin(base_url, "/sitemap_index.xml"),
                urljoin(base_url, "/wp-sitemap.xml"),
            ]

            urls: list[str] = []
            for sm_url in candidate_sitemaps:
                try:
                    sm_resp = await client.get(sm_url)
                    if sm_resp.status_code == 200:
                        sitemap_imgs = re.findall(r"<image:loc>(.*?)</image:loc>", sm_resp.text, flags=re.IGNORECASE)
                        for img in sitemap_imgs:
                            if img not in all_found_images:
                                all_found_images.append(img)

                        found_locs = re.findall(r"<loc>(.*?)</loc>", sm_resp.text)
                        sub_sitemaps = [loc for loc in found_locs if loc.endswith(".xml") and any(k in loc.lower() for k in ["product", "page", "post", "service", "item"])]
                        if sub_sitemaps:
                            try:
                                sub_resp = await client.get(sub_sitemaps[0])
                                if sub_resp.status_code == 200:
                                    sub_locs = re.findall(r"<loc>(.*?)</loc>", sub_resp.text)
                                    found_locs.extend(sub_locs)
                            except Exception:
                                pass

                        urls.extend(found_locs)
                        if urls:
                            break
                except Exception:
                    continue

            if not urls:
                try:
                    resp = await client.get(url, follow_redirects=True)
                    hrefs = re.findall(r'href=[\'"](.*?)[\'"]', resp.text)
                    for h in hrefs:
                        if h.startswith("/"):
                            urls.append(urljoin(base_url, h))
                        elif h.startswith(base_url):
                            urls.append(h)
                except Exception:
                    urls = []

            # Generic same-domain link selection (no industry/vertical bias)
            skip_substrings = (
                "/wp-json", "/wp-content", "/cdn-cgi", "mailto:", "tel:", "javascript:",
                "/login", "/signin", "/signup", "/cart", "/checkout", "/privacy", "/terms",
                ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".svg", ".css", ".js", ".xml",
            )
            priority_terms = (
                "about", "info", "schedule", "program", "event", "lineup", "speaker",
                "ticket", "pass", "register", "venue", "location", "direction", "nearby",
                "stay", "hotel", "food", "parking", "transport", "product", "service",
                "offering", "catalog", "pricing", "faq", "help", "contact", "guide",
            )
            scored_urls: list[tuple[int, str]] = []
            seen_urls: set[str] = {url.rstrip("/"), base_url.rstrip("/")}
            for raw_u in urls:
                clean_u = raw_u.split("#")[0].strip()
                norm_u = clean_u.rstrip("/")
                if not clean_u or norm_u in seen_urls:
                    continue
                parsed_u = urlparse(clean_u)
                if parsed_u.netloc and parsed_u.netloc != parsed.netloc:
                    continue
                lower_u = clean_u.lower()
                if any(bad in lower_u for bad in skip_substrings):
                    continue
                seen_urls.add(norm_u)
                score = sum(2 for term in priority_terms if term in lower_u)
                # Prefer shallow, clean navigation paths over deep blog archives
                depth = len([seg for seg in parsed_u.path.split("/") if seg])
                if depth <= 2:
                    score += 1
                scored_urls.append((score, clean_u))

            scored_urls.sort(key=lambda pair: pair[0], reverse=True)
            selected_urls = [u for _, u in scored_urls[:12]]

            if selected_urls:
                results = await asyncio.gather(*[fetch_and_clean(client, u) for u in selected_urls])
                for u, (text, page_imgs, page_colors) in zip(selected_urls, results):
                    for hc in page_colors:
                        if hc not in detected_color_candidates:
                            detected_color_candidates.append(hc)
                    for img in page_imgs:
                        if img not in all_found_images:
                            all_found_images.append(img)
                    if text:
                        page_sections.append((f"PAGE ({u})", text[:8000]))

            detected_theme_color = detected_color_candidates[0] if detected_color_candidates else None

            image_context = ""
            if all_found_images:
                image_context = "\n\nIMAGES FOUND ON WEBSITE:\n" + "\n".join(all_found_images[:10])

            full_knowledge_text = "\n\n".join(
                f"{label}:\n{body}" for label, body in page_sections
            )[:KNOWLEDGE_MAX_CHARS]

        crawled_pages = [{"path": "/", "url": url, "status": "indexed"}]
        for u in selected_urls:
            p = urlparse(u).path or "/"
            crawled_pages.append({"path": p, "url": u, "status": "indexed"})

        system_instruction = (
            "You are an expert AI architect. Extract a dynamic business ontology from the website text. "
            "Do NOT assume a standard industry schema (like 'tourism' or 'ecommerce'). Discover the actual model from the text.\n"
            "Extract into a valid JSON object with:\n"
            "- 'business_name': The official name of the business detected from the text.\n"
            "- 'business_description': A concise 1-2 sentence description of what the business does and who it serves.\n"
            "- 'business_type': Generically inferred business domain.\n"
            "- 'locations': Array of locations/cities where the business operates.\n"
            "- 'offerings': Array of objects representing what the business provides with 'name', 'type', 'description', 'url' (direct page URL from the links if present, else null), 'image_url', 'location', 'price_state' ('live' if numeric price stated, 'on_request' ONLY for quote-sold items, or 'unknown' for free tools/events/guides/unpriced items), and 'attributes'.\n"
            "- 'customer_tasks': Array of informational or callback tasks an AI website assistant can help with (do NOT invent external payment or registration forms).\n"
            "- 'required_information': Dictionary mapping each task name to an array of required fields.\n"
            "- 'actions': Array of supported actions.\n"
            "- 'capabilities': Array of dynamic capability cards.\n"
            "- 'potential_issues': Array of detected data gaps or warnings.\n"
            "- 'brand_color': Primary brand accent color detected from the website as a 7-char hex code like '#2563EB' (or omit if unclear).\n"
            "- 'knowledge': Concise factual summary of key policies, schedules, timings, and FAQs.\n"
            "- 'greeting': A short, mature, professional greeting (under 12 words).\n"
            "- 'chips': Array of 3-5 short phrases for quick action suggestion chips.\n"
            "Respond ONLY with a valid JSON object."
        )

        theme_hint = (
            f"\nDetected CSS/meta brand color candidates: {', '.join(detected_color_candidates[:5])}"
            if detected_color_candidates
            else ""
        )
        data = await _extract_ontology_with_budget(
            llm,
            system_instruction,
            page_sections,
            tier=tier,
            extra_footer=f"{image_context}{theme_hint}",
        )

        raw_offerings = data.get("offerings") or []
        clean_offerings = []
        for i, item in enumerate(raw_offerings):
            if not isinstance(item, dict):
                continue
            img_url = item.get("image_url")
            if not (img_url and isinstance(img_url, str) and img_url.startswith("http")):
                img_url = all_found_images[i] if i < len(all_found_images) else None
            item_url = item.get("url")
            clean_item_url = (
                item_url.strip()
                if isinstance(item_url, str) and item_url.strip().startswith(("http://", "https://"))
                else None
            )
            clean_offerings.append({
                "name": item.get("name", f"Offering {i+1}"),
                "type": item.get("type", "Offering"),
                "description": item.get("description", ""),
                "url": clean_item_url,
                "image_url": img_url,
                "location": item.get("location") if isinstance(item.get("location"), dict) else {},
                "attributes": item.get("attributes") if isinstance(item.get("attributes"), dict) else {},
                "price_state": item.get("price_state") if item.get("price_state") in ("live", "on_request", "unknown", "stale") else "unknown",
            })

        ai_summary = str(data.get("knowledge") or "").strip()
        combined_knowledge = (
            f"{ai_summary}\n\n{full_knowledge_text}".strip()
            if ai_summary and full_knowledge_text
            else (full_knowledge_text or ai_summary)
        )[:KNOWLEDGE_MAX_CHARS]

        raw_brand_color = str(data.get("brand_color") or detected_theme_color or "").strip()
        valid_brand_color = raw_brand_color if re.match(r"\A#[0-9a-fA-F]{6}\Z", raw_brand_color) else None

        return {
            "business_name": data.get("business_name") or urlparse(url).netloc.split(":")[0],
            "business_description": data.get("business_description") or "Extracted website content.",
            "business_type": data.get("business_type") or "Business",
            "brand_color": valid_brand_color,
            "locations": data.get("locations") or [],
            "offerings": clean_offerings,
            "customer_tasks": data.get("customer_tasks") or [],
            "required_information": data.get("required_information") or {},
            "actions": data.get("actions") or [],
            "capabilities": data.get("capabilities") or [],
            "potential_issues": data.get("potential_issues") or [],
            "crawled_pages": crawled_pages,
            "knowledge": combined_knowledge,
            "greeting": data.get("greeting") or "Hello! How can I help you today?",
            "chips": data.get("chips") or ["Ask a Question", "View Offerings"],
        }

    async def extract_from_document(
        self, filename: str, content: bytes, tier: str = "fast", llm: LLMRouter | None = None
    ) -> dict[str, Any]:
        """Extract text from an uploaded document and use LLM to discover business info."""
        extracted = extract(filename or "uploaded_file", content)
        text = extracted.text[:KNOWLEDGE_MAX_CHARS]

        system_instruction = (
            "You are an expert AI architect. Extract a dynamic business ontology from the document text. "
            "Do NOT assume a standard industry schema. Discover the actual model from the text.\n"
            "Extract into a valid JSON object with:\n"
            "- 'business_name': The official name of the business detected from the document.\n"
            "- 'business_description': A concise 1-2 sentence description.\n"
            "- 'business_type': Generically inferred business domain.\n"
            "- 'locations': Array of locations/cities.\n"
            "- 'offerings': Array of objects representing what the business provides.\n"
            "- 'customer_tasks': Array of visitor tasks.\n"
            "- 'required_information': Dictionary mapping each task name to an array of required fields.\n"
            "- 'actions': Array of supported actions.\n"
            "- 'capabilities': Array of dynamic capability cards.\n"
            "- 'potential_issues': Array of detected data gaps or warnings.\n"
            "- 'knowledge': Concise factual knowledge summary extracted from the text.\n"
            "- 'greeting': A short greeting under 12 words.\n"
            "- 'chips': Array of 3-4 quick action chips.\n"
            "Respond ONLY with a valid JSON object."
        )

        data = await _extract_ontology_with_budget(
            llm,
            system_instruction,
            [(filename or "DOCUMENT", text)],
            tier=tier,
        )
        ai_summary = str(data.get("knowledge") or "").strip()
        combined_knowledge = (
            f"{ai_summary}\n\n{text}".strip()
            if ai_summary and text
            else (text or ai_summary)
        )[:KNOWLEDGE_MAX_CHARS]

        return {
            "business_name": data.get("business_name") or filename or "Uploaded Business",
            "business_description": data.get("business_description") or "Extracted document content.",
            "business_type": data.get("business_type") or "General Business",
            "locations": data.get("locations") or [],
            "offerings": data.get("offerings") or [],
            "customer_tasks": data.get("customer_tasks") or [],
            "required_information": data.get("required_information") or {},
            "actions": data.get("actions") or [],
            "capabilities": data.get("capabilities") or [],
            "potential_issues": data.get("potential_issues") or [],
            "crawled_pages": [{"path": filename or "uploaded_doc", "url": filename or "doc", "status": "indexed"}],
            "knowledge": combined_knowledge,
            "greeting": data.get("greeting") or "Hello! How can I help you today?",
            "chips": data.get("chips") or ["Ask a Question"],
            "extracted_text": text,
        }
