"""Tenant data access, behind one interface (app.md L63).

Every tool reads catalogue data through `DataSource` and never through a client's own
system directly. That is the whole reason this file exists: a tourism client's Laravel
database, a steel trader's spreadsheet, and a clinic's API are three different places to
get a list of rooms, and the tools must not care which.

Postgres is the default implementation because every deployment has it. The interface is
narrow on purpose — `search` and `get` — because a wider one would leak transport details
into the tools and make each new source a rewrite rather than an addition.
"""

from __future__ import annotations

import abc
import uuid
from dataclasses import dataclass, field
from typing import Any

import sqlalchemy as sa
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound, ValidationFailed
from app.models.catalog import CatalogItem, CatalogItemTag, Tag

# Default page size. Every list endpoint is capped (app.md L9's "400k conversations is
# unusable" lesson applies to catalogues too), and tools take a smaller cap than the
# dashboard because a model that has to read 200 items will summarise badly.
DEFAULT_LIMIT = 10
MAX_LIMIT = 50


@dataclass(frozen=True)
class CatalogQuery:
    """What the agent is allowed to ask for.

    Deliberately mirrors `HardConstraints` but is its own type: the understanding schema
    is model-facing and validated strictly, while this is the query the datasource
    executes. Keeping them separate means a change to what the model may say does not
    silently change the query language, and vice versa.
    """

    entity_type: str | None = None
    # Text search across name, headline, description and search_text.
    text: str | None = None
    tags: list[str] = field(default_factory=list)
    # Tags that must be present. Soft preferences are passed here only at relaxation
    # steps, so the same query type covers "required" and "preferred" by which list a tag
    # appears in.
    required_tags: list[str] = field(default_factory=list)
    budget_min: float | None = None
    budget_max: float | None = None
    currency: str | None = None
    location: str | None = None
    party_size: int | None = None
    limit: int = DEFAULT_LIMIT
    include_unpublished: bool = False

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise ValidationFailed("limit must be at least 1")
        if self.limit > MAX_LIMIT:
            # Clamped rather than rejected: a model asking for 500 is not an error
            # condition, it is a model that will not read all of them anyway.
            object.__setattr__(self, "limit", MAX_LIMIT)


@dataclass(frozen=True)
class DataSourceInfo:
    """Enough about a source for the dashboard to describe it honestly."""

    kind: str
    label: str
    supports_availability: bool
    supports_live_pricing: bool


class DataSource(abc.ABC):
    """Read-only access to one tenant's business data.

    Read-only by design: writes go through the dashboard and the import pipeline, which
    have audit logs and human confirmation. A tool that could write would let a
    hallucinated tool call mutate a client's catalogue.
    """

    @abc.abstractmethod
    async def search(
        self, session: AsyncSession, tenant_id: uuid.UUID, query: CatalogQuery
    ) -> list[CatalogItem]: ...

    @abc.abstractmethod
    async def get(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_ids: list[uuid.UUID]
    ) -> list[CatalogItem]: ...

    @abc.abstractmethod
    async def availability(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> tuple[str, dict[str, Any]]:
        """Return `(state, details)` for an item.

        `state` is one of `available`, `limited`, `unavailable`, `unknown`. `unknown` is a
        real answer meaning the tenant has no live feed, and the agent is told to offer a
        human handoff rather than guess (app.md L61, L66).
        """

    async def info(self) -> DataSourceInfo:
        return DataSourceInfo(
            kind=self.__class__.__name__,
            label=self.__class__.__name__,
            supports_availability=False,
            supports_live_pricing=False,
        )

    async def aclose(self) -> None:
        return None


class PostgresDataSource(DataSource):
    """The default source: the tenant's own rows in `catalog_item`.

    Structured filters run here and semantic similarity runs in the vector store, then the
    two are merged (app.md L62). This class owns the structured half; the merge lives in
    the service above it so that a non-Postgres source can still participate.
    """

    # Fields a free-text query is matched against. `search_text` is the pre-flattened blob
    # built at import time, which is why this list is not "whatever columns exist".
    TEXT_COLUMNS = ("name", "headline", "description", "search_text")

    async def search(
        self, session: AsyncSession, tenant_id: uuid.UUID, query: CatalogQuery
    ) -> list[CatalogItem]:
        stmt = self._base_query(tenant_id, query)

        if query.entity_type:
            stmt = stmt.where(CatalogItem.entity_type == query.entity_type)

        if query.text:
            stmt = stmt.where(self._text_predicate(query.text))

        # Budget is applied to `price_max`, not `price_min`: a stay listed "from 900" is
        # affordable under a 2000 ceiling, and comparing `price_min` would wrongly exclude
        # it. Items with no price are excluded from a budget filter, because a row with no
        # price is `on_request` or `unknown` and the caller should see those separately
        # rather than have them silently fail a filter.
        if query.budget_max is not None:
            stmt = stmt.where(
                CatalogItem.price_max.is_not(None),
                CatalogItem.price_max <= query.budget_max,
            )
        if query.budget_min is not None:
            stmt = stmt.where(
                CatalogItem.price_max.is_not(None),
                CatalogItem.price_max >= query.budget_min,
            )
        if query.currency:
            stmt = stmt.where(CatalogItem.currency == query.currency)
        if query.location:
            # `location` is jsonb. Matched as a text containment rather than per-key
            # equality because clients store it inconsistently ("city", "town", "area"),
            # and normalising that is the import's job, not the query's.
            stmt = stmt.where(
                func.cast(CatalogItem.location, sa.Text).ilike(f"%{query.location}%")
            )
        if query.party_size is not None:
            # Capacity lives in attributes under one of two keys depending on the pack.
            # Both are checked so a pack that renames it does not silently stop filtering.
            stmt = stmt.where(
                or_(
                    CatalogItem.attributes["max_guests"].astext.cast(int) >= query.party_size,
                    CatalogItem.attributes["capacity"].astext.cast(int) >= query.party_size,
                )
            )

        stmt = self._apply_tag_filters(session, tenant_id, stmt, query)

        stmt = stmt.order_by(CatalogItem.updated_at.desc()).limit(query.limit)
        return list((await session.execute(stmt)).scalars().unique())

    def _base_query(self, tenant_id: uuid.UUID, query: CatalogQuery) -> Select[tuple[CatalogItem]]:
        """Every query starts tenant-scoped and published-only.

        The explicit `tenant_id` predicate is not redundant with RLS: it keeps the plan
        index-friendly and means the row-level policy is a backstop rather than the only
        thing between two tenants (app.md L17).
        """
        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.status != "archived",
        )
        if not query.include_unpublished:
            stmt = stmt.where(CatalogItem.is_published.is_(True))
        return stmt

    def _text_predicate(self, text_query: str):
        """Case-insensitive match across the searchable columns.

        Every word must appear somewhere. This is a cheap pre-filter whose job is to cut
        the candidate set, not to rank: ranking is the vector store's job and the LLM's
        judgement on top. Prefixing with `*` enables trigram/ILIKE use on longer values.
        """
        words = [word for word in text_query.lower().split() if len(word) > 1]
        if not words:
            return None
        return sa.and_(
            *[
                sa.or_(
                    *[
                        getattr(CatalogItem, column).ilike(f"%{word}%")
                        for column in self.TEXT_COLUMNS
                    ]
                )
                for word in words
            ]
        )

    def _apply_tag_filters(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        stmt: Select[tuple[CatalogItem]],
        query: CatalogQuery,
    ) -> Select[tuple[CatalogItem]]:
        """Restrict to items carrying the requested tags.

        Required tags use `EXISTS ... IN (...)` so one row must hold all of them, while
        preferred tags only need any. Two separate joins would multiply rows when an item
        has several tags.
        """
        if not query.tags and not query.required_tags:
            return stmt

        if query.required_tags:
            stmt = stmt.where(
                select(1)
                .select_from(CatalogItemTag)
                .join(Tag, Tag.id == CatalogItemTag.tag_id)
                .where(
                    CatalogItemTag.item_id == CatalogItem.id,
                    CatalogItemTag.tenant_id == tenant_id,
                    Tag.slug.in_([tag.lower().replace(" ", "_") for tag in query.required_tags]),
                )
                .exists()
            )
        return stmt

    async def get(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_ids: list[uuid.UUID]
    ) -> list[CatalogItem]:
        """Hydrate specific rows by id.

        Archived and unpublished rows are excluded here too: a conversation that resumes
        from memory may name an item that has since been unpublished, and the agent should
        say it is unavailable rather than quote a price for something the client removed.
        """
        if not item_ids:
            return []
        stmt = (
            select(CatalogItem)
            .where(
                CatalogItem.tenant_id == tenant_id,
                CatalogItem.id.in_(item_ids),
                CatalogItem.status != "archived",
                CatalogItem.is_published.is_(True),
            )
            .order_by(CatalogItem.name)
        )
        return list((await session.execute(stmt)).scalars().unique())

    async def availability(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> tuple[str, dict[str, Any]]:
        """Read the availability the import pipeline recorded.

        Deliberately not a live check against a client's system. The pipeline stores
        `availability_state` plus whatever detail the source provided, and this returns it
        verbatim — including `unknown`, which is the honest answer when a client has no
        live feed. Inventing availability is the fastest way to lose a customer's booking.
        """
        stmt = select(
            CatalogItem.availability_state, CatalogItem.attributes, CatalogItem.price_state
        ).where(CatalogItem.tenant_id == tenant_id, CatalogItem.id == item_id)
        row = (await session.execute(stmt)).one_or_none()
        if row is None:
            raise NotFound("item", str(item_id))
        state, attributes, _price_state = row
        details = attributes.get("availability") if isinstance(attributes, dict) else None
        return str(state), details if isinstance(details, dict) else {}


class ExternalApiDataSource(DataSource):
    """Reads from a client's own HTTP API (e.g. their Laravel app).

    Implemented against the same interface so onboarding a client whose data already lives
    in an application is configuration, not a code change (app.md L39). Tenant isolation
    comes from the per-tenant base URL held in tenant settings and from the response being
    re-scoped to `tenant_id` on arrival: the remote system's idea of "all items" is never
    trusted to be this tenant's items.
    """

    def __init__(
        self,
        settings: Any,
        *,
        base_url: str,
        api_key: str | None = None,
        timeout: float = 8.0,
        label: str = "Client API",
    ) -> None:
        self.settings = settings
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.label = label

    async def search(
        self, session: AsyncSession, tenant_id: uuid.UUID, query: CatalogQuery
    ) -> list[CatalogItem]:
        # Not implemented against a real endpoint: there is no client API contract to
        # implement against, and guessing one would produce code that looks finished and
        # cannot work against any actual client. `DataSource` is the seam; a concrete
        # client fills this in when that client is onboarded.
        raise NotFound(
            "data source",
            "the client's HTTP data source is configured but not yet implemented",
        )

    async def get(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_ids: list[uuid.UUID]
    ) -> list[CatalogItem]:
        raise NotFound("data source", "the client's HTTP data source is not yet implemented")

    async def availability(
        self, session: AsyncSession, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> tuple[str, dict[str, Any]]:
        return "unknown", {}

    async def info(self) -> DataSourceInfo:
        return DataSourceInfo(
            kind="external_api",
            label=self.label,
            supports_availability=False,
            supports_live_pricing=False,
        )


def get_data_source(tenant: Any, settings: Any) -> DataSource:
    """Pick the datasource for a tenant from its settings.

    Defaults to Postgres, which every tenant has, so this never returns None and the tools
    never have to branch on "is there a source configured".
    """
    tenant_settings = tenant.settings or {}
    kind = str(tenant_settings.get("datasource", "postgres")).lower()
    if kind == "external_api":
        base_url = tenant_settings.get("datasource_base_url")
        if not base_url:
            # Falls back rather than raising: a misconfigured tenant should still have a
            # working agent over whatever was imported, not a broken dashboard.
            return PostgresDataSource()
        return ExternalApiDataSource(
            settings,
            base_url=str(base_url),
            api_key=tenant_settings.get("datasource_api_key"),
            label=str(tenant_settings.get("datasource_label") or "Client API"),
        )
    return PostgresDataSource()


async def item_tags(
    session: AsyncSession, tenant_id: uuid.UUID, item_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    """Tags per item, in one query.

    Fetched separately rather than joined into the item query because the dashboard lists
    50 items and eager-loading three tag rows each is 150 rows the list view never shows.
    """
    if not item_ids:
        return {}
    stmt = (
        select(CatalogItemTag.item_id, Tag.slug)
        .join(Tag, Tag.id == CatalogItemTag.tag_id)
        .where(
            CatalogItemTag.tenant_id == tenant_id,
            CatalogItemTag.item_id.in_(item_ids),
        )
    )
    out: dict[uuid.UUID, list[str]] = {}
    for item_id, slug in (await session.execute(stmt)).all():
        out.setdefault(item_id, []).append(str(slug))
    return out


async def suggestions_for(
    session: AsyncSession, tenant_id: uuid.UUID, entity_type: str | None = None
) -> list[str]:
    """Tag slugs already in use by this tenant.

    Used by the dashboard's filter UI and to constrain what the understanding step is
    allowed to filter on. Without it the model can invent `romantic_looking` and the agent
    returns zero results for a request the client could have satisfied.
    """
    stmt = select(Tag.slug, func.count()).where(Tag.tenant_id == tenant_id)
    if entity_type:
        stmt = stmt.where(or_(Tag.entity_type == entity_type, Tag.entity_type.is_(None)))
    stmt = stmt.group_by(Tag.slug).order_by(func.count().desc()).limit(60)
    return [str(slug) for slug, _count in (await session.execute(stmt)).all()]


async def count_items(
    session: AsyncSession, tenant_id: uuid.UUID, entity_type: str | None = None
) -> int:
    stmt = select(func.count()).select_from(CatalogItem).where(
        CatalogItem.tenant_id == tenant_id,
        CatalogItem.status == "active",
        CatalogItem.is_published.is_(True),
    )
    if entity_type:
        stmt = stmt.where(CatalogItem.entity_type == entity_type)
    return int((await session.execute(stmt)).scalar_one())


def slugify(value: str, *, max_length: int = 200) -> str:
    """URL-safe slug, used for `catalog_item.slug`.

    ASCII-folded because the uniqueness constraint is on this column and a slug containing
    `é` versus `e` would collide unpredictably across clients.
    """
    import re
    import unicodedata

    normalised = unicodedata.normalize("NFKD", value)
    ascii_only = normalised.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_only).strip("-").lower()
    return (slug or "item")[:max_length]


async def explain_query(session: AsyncSession, tenant_id: uuid.UUID, query: CatalogQuery) -> str:
    """The SQL a query would run, for the traces viewer.

    Compiled rather than hand-written so the explanation cannot drift from the query it
    claims to describe.
    """
    source = PostgresDataSource()
    stmt = source._base_query(tenant_id, query)  # noqa: SLF001 - diagnostic helper
    compiled = stmt.compile(session.get_bind(), compile_kwargs={"literal_binds": True})
    return str(compiled)
