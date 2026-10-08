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

        total_chunks = await self.repo.count_chunks(tenant_id)
        indexed_chunks = await self.repo.count_chunks(tenant_id, embedding_state="indexed")

        return DocumentResponse(
            id=str(doc.id),
            title=doc.title,
            source_type=doc.source_type,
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
        async def fetch_and_clean(client: httpx.AsyncClient, target_url: str) -> tuple[str, list[str]]:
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

                text = re.sub(r"<(script|style).*?>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
                text = re.sub(r"<[^>]+>", " ", text)
                clean_text = re.sub(r"\s+", " ", text).strip()
                return clean_text, extracted_imgs[:8]
            except Exception:
                return "", []

        async with httpx.AsyncClient(timeout=15.0) as client:
            home_text, all_found_images = await fetch_and_clean(client, url)
            all_text = f"HOMEPAGE:\n{home_text}\n\n"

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

            priority_keywords = ["product", "service", "offering", "tmt", "steel", "about", "catalog", "pricing", "contact", "spec"]
            selected_urls: list[str] = []
            for u in urls:
                if u == url or u == base_url or u == base_url + "/":
                    continue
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

            image_context = ""
            if all_found_images:
                image_context = "\nIMAGES FOUND ON WEBSITE:\n" + "\n".join(all_found_images[:15])

            final_text = (all_text + image_context)[:120000]

        if llm is None:
            return {
                "business_name": urlparse(url).netloc.split(":")[0],
                "business_description": "Extracted website content.",
                "business_type": "Business",
                "offerings": [],
                "customer_tasks": [],
                "required_information": {},
                "actions": [],
                "capabilities": [],
                "potential_issues": [],
                "crawled_pages": [{"path": "/", "url": url, "status": "indexed"}],
                "knowledge": final_text[:5000],
                "greeting": "Hello! How can I help you today?",
                "chips": ["Request Quote", "View Offerings"],
            }

        system_instruction = (
            "You are an expert AI architect. Extract a dynamic business ontology from the website text. "
            "Do NOT assume a standard industry schema (like 'tourism' or 'ecommerce'). Discover the actual model from the text.\n"
            "Extract into a valid JSON object with:\n"
            "- 'business_name': The official name of the business detected from the text.\n"
            "- 'business_description': A concise 1-2 sentence description of what the business does and who it serves.\n"
            "- 'business_type': Generically inferred business domain.\n"
            "- 'locations': Array of locations/cities where the business operates.\n"
            "- 'offerings': Array of objects representing what the business provides with 'name', 'type', 'description', 'image_url', and 'attributes'.\n"
            "- 'customer_tasks': Array of visitor tasks.\n"
            "- 'required_information': Dictionary mapping each task name to an array of required fields.\n"
            "- 'actions': Array of supported actions.\n"
            "- 'capabilities': Array of dynamic capability cards.\n"
            "- 'potential_issues': Array of detected data gaps or warnings.\n"
            "- 'knowledge': Detailed factual knowledge extracted from the text.\n"
            "- 'greeting': A short, mature, professional greeting (under 12 words).\n"
            "- 'chips': Array of 3-5 short phrases for quick action suggestion chips.\n"
            "Respond ONLY with a valid JSON object."
        )

        messages = [
            LLMMessage(role="system", content=system_instruction),
            LLMMessage(role="user", content=f"Website Text Data:\n{final_text}")
        ]

        result = await llm.complete(messages, tier=tier, purpose="general", json_mode=True)
        data = json.loads(result.text)

        raw_offerings = data.get("offerings", [])
        clean_offerings = []
        for i, item in enumerate(raw_offerings):
            img_url = item.get("image_url")
            if not (img_url and isinstance(img_url, str) and img_url.startswith("http")):
                img_url = all_found_images[i] if i < len(all_found_images) else None
            clean_offerings.append({
                "name": item.get("name", f"Offering {i+1}"),
                "type": item.get("type", "Product"),
                "description": item.get("description", ""),
                "image_url": img_url,
                "attributes": item.get("attributes", {}),
                "price_state": item.get("price_state", "on_request"),
            })

        crawled_pages = [{"path": "/", "url": url, "status": "indexed"}]
        for u in selected_urls:
            p = urlparse(u).path or "/"
            crawled_pages.append({"path": p, "url": u, "status": "indexed"})

        return {
            "business_name": data.get("business_name", urlparse(url).netloc.split(":")[0]),
            "business_description": data.get("business_description", "Could not determine business summary."),
            "business_type": data.get("business_type", "Business"),
            "locations": data.get("locations", []),
            "offerings": clean_offerings,
            "customer_tasks": data.get("customer_tasks", []),
            "required_information": data.get("required_information", {}),
            "actions": data.get("actions", []),
            "capabilities": data.get("capabilities", []),
            "potential_issues": data.get("potential_issues", []),
            "crawled_pages": crawled_pages,
            "knowledge": data.get("knowledge", ""),
            "greeting": data.get("greeting", "Hello! How can I help you today?"),
            "chips": data.get("chips", ["Request Quote", "View Products"]),
        }

    async def extract_from_document(
        self, filename: str, content: bytes, tier: str = "fast", llm: LLMRouter | None = None
    ) -> dict[str, Any]:
        """Extract text from an uploaded document and use LLM to discover business info."""
        extracted = extract(filename or "uploaded_file", content)
        text = extracted.text[:120000]

        if llm is None:
            return {
                "business_name": filename or "Uploaded Document",
                "business_description": "Extracted document content.",
                "business_type": "General Business",
                "offerings": [],
                "customer_tasks": [],
                "required_information": {},
                "actions": [],
                "capabilities": [],
                "potential_issues": [],
                "crawled_pages": [{"path": filename or "uploaded_doc", "url": filename or "doc", "status": "indexed"}],
                "knowledge": text[:5000],
                "greeting": "Hello! How can I help you today?",
                "chips": ["Ask a Question"],
                "extracted_text": text,
            }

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
            "- 'knowledge': Detailed factual knowledge extracted from the text.\n"
            "- 'greeting': A short greeting under 12 words.\n"
            "- 'chips': Array of 3-4 quick action chips.\n"
            "Respond ONLY with a valid JSON object."
        )

        messages = [
            LLMMessage(role="system", content=system_instruction),
            LLMMessage(role="user", content=f"Text: {text}")
        ]

        result = await llm.complete(messages, tier=tier, purpose="general", json_mode=True)
        data = json.loads(result.text)

        return {
            "business_name": data.get("business_name", filename or "Uploaded Business"),
            "business_description": data.get("business_description", "Could not determine business summary."),
            "business_type": data.get("business_type", "General Business"),
            "locations": data.get("locations", []),
            "offerings": data.get("offerings", []),
            "customer_tasks": data.get("customer_tasks", []),
            "required_information": data.get("required_information", {}),
            "actions": data.get("actions", []),
            "capabilities": data.get("capabilities", []),
            "potential_issues": data.get("potential_issues", []),
            "crawled_pages": [{"path": filename or "uploaded_doc", "url": filename or "doc", "status": "indexed"}],
            "knowledge": data.get("knowledge", ""),
            "greeting": data.get("greeting", "Hello! How can I help you today?"),
            "chips": data.get("chips", ["Ask a Question"]),
            "extracted_text": text,
        }
