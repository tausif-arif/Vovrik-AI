"""Contracts for client data injection (app.md L82-83).

The onboarding flow is: upload the spreadsheet the business already keeps → see a mapping
the assistant proposed → correct it → see exactly what would be imported → confirm → rows
land.

These schemas are the client's side of that conversation. `MappingProposal` and
`ImportPreview` are what the dashboard renders, so every field here exists because the
client needs to see it before approving.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PriceState = Literal["live", "on_request", "stale"]
AvailabilityState = Literal["available", "limited", "unavailable", "unknown"]

IGNORED = "ignore"

CANONICAL_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "name", "headline", "description", "entity_type", "external_ref", "price_min",
        "price_max", "currency", "availability", "tags", "location", "phone", "whatsapp",
        "email", "url", "image_url",
    }
) | {IGNORED}


class MappedField(BaseModel):
    """One column's decision."""

    model_config = ConfigDict(extra="forbid")

    field: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    # Set when the client overrides the assistant. Recorded so the mapping quality can be
    # reviewed later without guessing whether a column was a good match.
    confirmed_by_user: bool = False

    @field_validator("field")
    @classmethod
    def _known_field(cls, value: str) -> str:
        if value not in CANONICAL_FIELD_NAMES:
            raise ValueError(
                f'"{value}" is not a field the importer knows. Use one of: '
                f"{', '.join(sorted(CANONICAL_FIELD_NAMES - {IGNORED}))} or 'ignore'."
            )
        return value


class ColumnMapping(BaseModel):
    """The whole sheet's mapping: spreadsheet column → catalogue field."""

    model_config = ConfigDict(extra="forbid")

    columns: dict[str, MappedField] = Field(default_factory=dict)
    entity_type: str | None = Field(
        default=None,
        max_length=64,
        description="Overrides the pack default when the sheet holds one type of thing.",
    )
    default_currency: str | None = Field(default=None, max_length=3)

    @field_validator("default_currency")
    @classmethod
    def _iso_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        upper = value.strip().upper()
        if len(upper) != 3 or not upper.isalpha():
            raise ValueError(f'"{value}" is not a 3-letter currency code, e.g. INR.')
        return upper

    def fields_used(self) -> set[str]:
        return {entry.field for entry in self.columns.values()}

    def to_frontend(self) -> dict[str, Any]:
        """Column → field, which is all the dashboard needs to render selects."""
        return {column: entry.field for column, entry in self.columns.items()}


class ColumnProposal(BaseModel):
    """One proposal from the assistant's mapping suggestion."""

    model_config = ConfigDict(extra="ignore")

    field: str
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class RejectedRow(BaseModel):
    """A row the import skipped, and why in terms the client can act on."""

    model_config = ConfigDict(extra="forbid")

    line: str
    reason: str


class MappingProposal(BaseModel):
    """The assistant's proposed mapping, for the client to review."""

    mapping: ColumnMapping
    entity_type: str | None = None
    sample_rows: list[dict[str, str]] = Field(default_factory=list)
    headers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ImportPreview(BaseModel):
    """What a confirmed import would do. Nothing is written until it is confirmed."""

    job_id: str
    entity_type: str
    mapping: ColumnMapping
    total_rows: int
    created_estimate: int
    updated_estimate: int
    samples: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    rejected: list[RejectedRow] = Field(default_factory=list)


class ImportResult(BaseModel):
    """What the import actually did."""

    job_id: str
    created: int
    updated: int
    rejected: int
    tagged: int
    warnings: list[str] = Field(default_factory=list)
    rejected_samples: list[RejectedRow] = Field(default_factory=list)
    searchable: bool = Field(
        default=True,
        description="False when indexing has not run yet, so items exist but free-text "
        "search cannot find them yet.",
    )


class CatalogItemWrite(BaseModel):
    """Manual item creation/edit from the dashboard, same coercion as an import."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=256)
    entity_type: str = Field(default="item", max_length=64)
    headline: str | None = Field(default=None, max_length=512)
    description: str | None = None
    external_ref: str | None = Field(default=None, max_length=128)
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    availability_state: AvailabilityState = "unknown"
    attributes: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    location: dict[str, Any] = Field(default_factory=dict)
    contact: dict[str, Any] = Field(default_factory=dict)
    is_published: bool = True

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        out: list[str] = []
        for tag in value:
            cleaned = re.sub(r"[^a-z0-9\s_-]", "", tag.strip().lower())
            cleaned = re.sub(r"[\s-]+", "_", cleaned).strip("_")[:128]
            if cleaned:
                out.append(cleaned)
        return out


class CatalogItemView(BaseModel):
    """An item as the dashboard shows it. Full records, not the model's summary view."""

    id: str
    name: str
    entity_type: str
    slug: str
    headline: str | None = None
    description: str | None = None
    external_ref: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    currency: str | None = None
    price_state: PriceState = "on_request"
    availability_state: AvailabilityState = "unknown"
    attributes: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    location: dict[str, Any] = Field(default_factory=dict)
    contact: dict[str, Any] = Field(default_factory=dict)
    is_published: bool = True
    embedding_state: str = "pending"
    updated_at: str | None = None


class ImportJobView(BaseModel):
    """A job's current state, so the dashboard can resume after a reload."""

    id: str
    source_type: str
    filename: str | None = None
    status: str
    entity_type: str | None = None
    total_rows: int = 0
    processed_rows: int = 0
    created_rows: int = 0
    updated_rows: int = 0
    rejected_rows: int = 0
    error: str | None = None
    created_at: str


class CoercedRow(BaseModel):
    """One spreadsheet row, validated into the shape a catalogue item needs.

    Exists as a schema rather than a bare dict so a bad row fails with a column name
    attached, and so the preview and the import cannot drift apart: both go through this.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str
    entity_type: str = "item"
    headline: str | None = None
    description: str | None = None
    external_ref: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    currency: str | None = None
    availability_state: AvailabilityState = "unknown"
    price_state: PriceState = "on_request"
    attributes: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    location: dict[str, Any] = Field(default_factory=dict)
    contact: dict[str, Any] = Field(default_factory=dict)

    def to_preview_dict(self) -> dict[str, Any]:
        """Compact shape for the preview table.

        Truncates prose because the point of a sample is to check the *mapping*, and a
        client reading five full descriptions cannot see whether the columns are right.
        """
        return {
            "name": self.name,
            "entity_type": self.entity_type,
            "price": self.price_label(),
            "availability": self.availability_state,
            "tags": self.tags[:6],
            "location": next(iter(self.location.values()), None),
            "description": (self.description or self.headline or "")[:120] or None,
        }

    def price_label(self) -> str | None:
        """Human-readable price for the preview and dashboard list.

        Explicit rather than clever because a range where only one bound is set is normal
        (a client's "Price from" column), and the label must not pretend it is a range.
        """
        currency_prefix = f"{self.currency} " if self.currency else ""
        low, high = self.price_min, self.price_max
        if low is None and high is None:
            return None
        if low is not None and high is not None:
            if low == high:
                return f"{currency_prefix}{low:g}".strip()
            return f"{currency_prefix}{low:g} - {currency_prefix}{high:g}".strip()
        bound = low if low is not None else high
        return f"{currency_prefix}{bound:g}".strip()


_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def parse_mapping_json(content: str) -> dict[str, ColumnProposal]:
    """Extract `{column: {field, confidence}}` from a model response.

    Deliberately forgiving about wrapping (fences, prose) and strict about content. A
    response naming a field that does not exist, or a column that is not in the sheet, is
    dropped rather than guessed at, so a hallucinated mapping can never silently redirect a
    client's prices into the wrong column.
    """
    if not content or not content.strip():
        return {}

    match = _JSON_OBJECT.search(content)
    if match is None:
        return {}

    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}

    if not isinstance(payload, dict):
        return {}

    raw_columns = payload.get("columns", payload)
    if not isinstance(raw_columns, dict):
        return {}

    proposals: dict[str, ColumnProposal] = {}
    for column, entry in raw_columns.items():
        if not isinstance(column, str) or column == "columns":
            continue
        if isinstance(entry, str):
            entry = {"field": entry}
        if not isinstance(entry, dict):
            continue
        field_name = entry.get("field")
        if not isinstance(field_name, str) or field_name not in CANONICAL_FIELD_NAMES:
            continue
        confidence = entry.get("confidence", 0.5)
        if not isinstance(confidence, (int, float)):
            confidence = 0.5
        proposals[column] = ColumnProposal(
            field=field_name, confidence=max(0.0, min(1.0, float(confidence)))
        )
    return proposals
