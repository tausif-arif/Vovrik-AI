"""Client data injection: CSV/Sheet import with LLM-assisted mapping (app.md L82-83).

This is how a client actually gets their data into the product. They upload the
spreadsheet they already keep their business in; the assistant proposes what each column
means; a human confirms; the rows land as catalogue items.

The human confirms. That is not a formality and not a future improvement — the brief says
"human confirms" (app.md L82), and an auto-committed guess about which column holds the
price is how a client's catalogue ends up with 40 rooms priced at their postcode. Nothing
is written until `confirm_import` runs with a mapping the client approved.
"""

from __future__ import annotations

import csv
import io
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound, ValidationFailed
from app.integrations.embeddings import EmbeddingClient
from app.llm.router import LLMRouter
from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.models.ingestion import IngestionJob
from app.schemas.imports import (
    CoercedRow,
    ColumnMapping,
    ColumnProposal,
    MappedField,
    PriceState,
    RejectedRow,
    parse_mapping_json,
)
from app.services.datasource import slugify

# Hard cap on an upload. A client's real catalogue is thousands of rows; anything past
# this is a full sync, which belongs in a job rather than a request.
MAX_IMPORT_ROWS = 5000
PREVIEW_ROWS = 5

# Canonical fields a client can map a column onto. These are the pack's vocabulary, not a
# fixed schema per industry: `attributes` catches whatever is left, which is why a steel
# trader and a clinic can use the same importer.
CANONICAL_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("name", "Name", "The item's title. The only required field."),
    ("headline", "Short line", "One sentence shown on a card."),
    ("description", "Description", "Full prose about the item."),
    ("entity_type", "Type", "What kind of thing this is, e.g. stay, restaurant, product."),
    ("external_ref", "Your ID", "The id this row has in your own system."),
    ("price_min", "Price from", "Lowest price."),
    ("price_max", "Price to", "Highest price, or the price if there is one."),
    ("currency", "Currency", "ISO code, e.g. INR, USD, THB."),
    ("availability", "Availability", "Free text or a count of what's available."),
    ("tags", "Tags", "Comma-separated tags."),
    ("location", "Location", "Area, city, or landmark."),
    ("phone", "Phone", "Contact number for this item."),
    ("whatsapp", "WhatsApp", "WhatsApp number for this item."),
    ("email", "Email", "Contact email for this item."),
    ("url", "URL", "Link to this item's page."),
    ("image_url", "Image URL", "Image for the card."),
)

FIELD_HINTS: dict[str, tuple[str, ...]] = {
    "name": ("name", "title", "property", "hotel", "item", "product", "place", "stay",
             "dish", "service", "doctor", "grade"),
    "headline": ("headline", "subtitle", "tagline", "short", "summary"),
    "description": ("description", "about", "details", "desc", "long", "info"),
    "entity_type": ("type", "category", "kind", "entity", "class"),
    "external_ref": ("id", "ref", "sku", "code", "sku_id", "external", "product_id"),
    "price_min": ("price_from", "from", "min_price", "starting", "lowest", "rate_from"),
    "price_max": ("price", "rate", "cost", "amount", "tariff", "fare", "mrp", "max_price"),
    "currency": ("currency", "curr", "ccy", "unit"),
    "availability": ("availability", "available", "stock", "rooms_left", "count", "qty"),
    "tags": ("tags", "tag", "labels", "features", "amenities", "keywords"),
    "location": ("location", "city", "area", "place", "address", "landmark", "region"),
    "phone": ("phone", "telephone", "mobile", "contact_number", "tel"),
    "whatsapp": ("whatsapp", "wa", "whatsapp_number"),
    "email": ("email", "mail", "e-mail"),
    "url": ("url", "link", "website", "href", "page"),
    "image_url": ("image", "photo", "picture", "img", "thumbnail", "image_url"),
}

CURRENCY_HINTS = {
    "rupee", "rupees", "rs", "rs.", "inr", "₹", "lakh", "lakhs",
    "dollar", "dollars", "usd", "$", "euro", "euros", "eur", "€",
    "baht", "thb", "฿", "dirham", "aed", "pound", "gbp", "£",
}


@dataclass
class ParsedFile:
    """A parsed upload, before any mapping decision."""

    header: list[str]
    rows: list[dict[str, str]]
    entity_hint: str | None = None


@dataclass
class ImportPlan:
    """What the import would do, for the client to approve."""

    job_id: uuid.UUID
    entity_type: str
    mapping: ColumnMapping
    total_rows: int
    samples: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    rejected: list[RejectedRow] = field(default_factory=list)
    created_estimate: int = 0
    updated_estimate: int = 0


# --- parsing -----------------------------------------------------------------


def parse_csv(filename: str, data: bytes, *, delimiter: str | None = None) -> ParsedFile:
    """Parse an uploaded spreadsheet into a header and rows.

    Sniffs the delimiter because exports arrive as comma, semicolon and tab separated
    depending on the client's locale, and asking them to convert the file first is the kind
    of friction that loses the onboarding.
    """
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            text_value = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValidationFailed(
            "Could not read that file's text encoding. Re-save it as UTF-8 CSV."
        )

    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text_value[:8192], delimiters=",\t;|").delimiter
        except csv.Error:
            delimiter = ","

    reader = csv.reader(io.StringIO(text_value), delimiter=delimiter)
    try:
        raw_header = next(reader)
    except StopIteration as exc:
        raise ValidationFailed("That file is empty.") from exc

    header = [column.strip() or f"Column {index + 1}" for index, column in enumerate(raw_header)]
    duplicates = _duplicates(header)
    if duplicates:
        raise ValidationFailed(
            f"Those column names appear more than once: {', '.join(duplicates)}. "
            "Rename them so each column is unique."
        )

    rows: list[dict[str, str]] = []
    for line_number, values in enumerate(reader, start=2):
        if not any(value.strip() for value in values):
            continue
        # Ragged rows are padded rather than rejected: one extra comma in a description
        # should not fail a 2000-row import.
        row = {
            header[index]: values[index].strip() if index < len(values) else ""
            for index in range(len(header))
        }
        row["__line__"] = str(line_number)
        rows.append(row)
        if len(rows) >= MAX_IMPORT_ROWS:
            break

    if not rows:
        raise ValidationFailed("That file has a header row but no data rows.")
    if len(rows) >= MAX_IMPORT_ROWS:
        raise ValidationFailed(
            f"That file has more than {MAX_IMPORT_ROWS} rows. Split it into batches, or "
            "use the full catalogue sync."
        )

    return ParsedFile(header=header, rows=rows, entity_hint=_entity_hint(header))


def parse_xlsx(filename: str, data: bytes) -> ParsedFile:
    """Read an Excel workbook's first sheet.

    The first sheet is the one a human means by "the file" - the one they were looking at
    when they exported it. Reading any other sheet would import tabs nobody asked for.
    Formulas are read as their cached values rather than re-evaluated: a workbook exported
    from Sheets usually carries no formula cache at all, and a cell that says `=B2*1.18`
    is not something to guess at.
    """
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - declared dependency
        raise ValidationFailed(
            "Excel uploads need the openpyxl package, which is not installed. Upload the "
            "sheet as CSV instead."
        ) from exc

    try:
        workbook = load_workbook(
            io.BytesIO(data), read_only=True, data_only=True
        )
    except Exception as exc:
        raise ValidationFailed(
            "That Excel file could not be opened. If it is an old .xls file, re-save it "
            "as .xlsx or CSV."
        ) from exc

    try:
        sheet = workbook.worksheets[0]
        rows_iter = sheet.iter_rows(values_only=True)
        try:
            raw_header = next(rows_iter)
        except StopIteration:
            raise ValidationFailed(f'"{sheet.title}" is an empty sheet.') from None

        header = [
            (str(cell).strip() if cell is not None else "") or f"Column {index + 1}"
            for index, cell in enumerate(raw_header)
        ]
        duplicates = _duplicates(header)
        if duplicates:
            raise ValidationFailed(
                f"Those column names appear more than once: {', '.join(duplicates)}. "
                "Rename them so each column is unique."
            )

        rows: list[dict[str, str]] = []
        for line_number, values in enumerate(rows_iter, start=2):
            cells = [_cell_text(value) for value in values]
            if not any(cells):
                continue
            row = {
                header[index]: cells[index] if index < len(cells) else ""
                for index in range(len(header))
            }
            row["__line__"] = str(line_number)
            rows.append(row)
            if len(rows) >= MAX_IMPORT_ROWS:
                break

        if not rows:
            raise ValidationFailed(f'"{sheet.title}" has a header row but no data rows.')
        if len(rows) >= MAX_IMPORT_ROWS:
            raise ValidationFailed(
                f"That sheet has more than {MAX_IMPORT_ROWS} rows. Split it into batches, "
                "or use the full catalogue sync."
            )
    finally:
        workbook.close()

    return ParsedFile(header=header, rows=rows, entity_hint=_entity_hint(header))


def _cell_text(value: Any) -> str:
    """Render an Excel cell as the text a human would have typed.

    Datetimes become ISO dates rather than Python reprs (`2024-03-01 00:00:00`), floats
    lose the `.0` Excel adds to whole numbers, and everything else is stringified.
    """
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if (
            value.hour, value.minute, value.second
        ) == (0, 0, 0) else value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_upload(filename: str, data: bytes) -> ParsedFile:
    """Parse an uploaded catalogue file, choosing the reader by extension."""
    suffix = _suffix_of(filename)
    if suffix == ".xlsx":
        return parse_xlsx(filename, data)
    if suffix == ".xls":
        raise ValidationFailed(
            "Old .xls files cannot be read. Open it and save as .xlsx or CSV - both work."
        )
    return parse_csv(filename, data, delimiter="\t" if suffix == ".tsv" else None)


def _suffix_of(filename: str) -> str:
    lowered = filename.strip().lower()
    return lowered[lowered.rfind(".") :] if "." in lowered else ""


def _duplicates(header: list[str]) -> list[str]:
    seen: set[str] = set()
    dupes: set[str] = set()
    for column in header:
        if column in seen:
            dupes.add(column)
        seen.add(column)
    return sorted(dupes)


def _entity_hint(header: list[str]) -> str | None:
    """Guess the entity type from column names.

    Only returns something when it is genuinely unambiguous, because the pack needs the
    right entity type to know which schema and filters apply. Guessing wrong is worse than
    asking in the mapping step.
    """
    joined = " ".join(header).lower()
    signals = {
        "stay": ("room", "rooms", "check_in", "checkin", "hotel", "guest", "occupancy"),
        "restaurant": ("menu", "cuisine", "dish", "table", "reservation"),
        "product": ("sku", "grade", "hs_code", "thickness", "diameter", "quantity"),
        "doctor": ("speciality", "specialty", "consultation", "opd", "degree"),
    }
    matches = [
        entity
        for entity, words in signals.items()
        if any(word in joined for word in words)
    ]
    return matches[0] if len(matches) == 1 else None


# --- mapping -----------------------------------------------------------------


def heuristic_mapping(parsed: ParsedFile) -> ColumnMapping:
    """Map columns without asking a model.

    Exact hint matching, longest hint first, so "price_from" wins over "price". This runs
    on its own first because it is instant, free, and correct often enough that most
    clients never need the model's opinion.
    """
    mapping = ColumnMapping()
    claimed: set[str] = set()
    ordered = sorted(
        (
            (field_name, hint)
            for field_name, hints in FIELD_HINTS.items()
            for hint in hints
        ),
        key=lambda pair: -len(pair[1]),
    )

    for column in parsed.header:
        normalised = _normalise(column)
        for field_name, hint in ordered:
            if field_name in claimed:
                continue
            if hint == normalised or hint in normalised:
                mapping.columns[column] = MappedField(field=field_name)
                claimed.add(field_name)
                break

    mapping.entity_type = parsed.entity_hint
    return mapping


async def suggest_mapping(
    parsed: ParsedFile,
    *,
    llm: LLMRouter,
    pack_definition: dict[str, Any],
    existing: ColumnMapping | None = None,
) -> tuple[ColumnMapping, list[str]]:
    """Propose a mapping, using the model for the columns heuristics could not place.

    The heuristic result is the base and the model only fills gaps, because a model that
    rewrites the whole mapping will occasionally "improve" a correct column match into a
    wrong one, and there is no way for a client to tell which columns were reliable.
    Returns the mapping plus warnings to show the client.
    """
    mapping = existing or heuristic_mapping(parsed)
    warnings: list[str] = []

    unmapped = [
        column for column in parsed.header if column not in mapping.columns
    ]
    if not unmapped:
        if "name" not in mapping.columns.values() and not any(
            entry.field == "name" for entry in mapping.columns.values()
        ):
            raise ValidationFailed(
                "No column looks like an item name. Map one column to 'Name' so rows have "
                "a title."
            )
        return mapping, warnings

    sample_rows = parsed.rows[:PREVIEW_ROWS]
    fields_listing = "\n".join(f"- {name}: {label}" for name, label, _ in CANONICAL_FIELDS)
    pack_hint = json_dumps(pack_definition.get("entities", []))
    columns_block = json_dumps(
        {column: [row.get(column, "") for row in sample_rows] for column in unmapped}
    )

    prompt = (
        "You are helping a business import its spreadsheet into a customer-service "
        "assistant.\n\n"
        f"This business is in the {pack_hint} category.\n\n"
        "For each column below, decide which field it should map to, or 'ignore' if it is "
        "not useful.\n\n"
        f"Available fields:\n{fields_listing}\n\n"
        f"Unmapped columns with sample values:\n{columns_block}\n\n"
        'Reply with JSON only, shaped exactly like: {"columns": {"column name": '
        '{"field": "price_max", "confidence": 0.9}}}'
    )

    try:
        result = llm.complete(
            [{"role": "user", "content": prompt}],
            tier="fast",
            purpose="understand",
            json_mode=True,
            max_tokens=1200,
            temperature=0.0,
        )
    except Exception as exc:  # noqa: BLE001 - mapping must never block an import
        warnings.append(
            "The assistant could not suggest a mapping for every column, so the rest were "
            "left for you to set."
        )
        warnings.append(_describe_llm_failure(exc))
        return mapping, warnings

    proposals = _parse_proposals(result.content)
    for column, proposal in proposals.items():
        if column not in unmapped:
            continue
        if proposal.field == "ignore" or proposal.field not in {
            name for name, _label, _hint in CANONICAL_FIELDS
        }:
            continue
        mapping.columns[column] = MappedField(
            field=proposal.field, confidence=proposal.confidence
        )
        if proposal.confidence < 0.6:
            warnings.append(
                f'"{column}" was mapped to {proposal.field.replace("_", " ")}, but the '
                "assistant was unsure. Worth a look."
            )

    still_unmapped = [
        column for column in parsed.header if column not in mapping.columns
    ]
    if still_unmapped:
        warnings.append(
            "Not used: " + ", ".join(f'"{column}"' for column in still_unmapped[:8]) + ". "
            "Map them if they matter."
        )
    return mapping, warnings


def _parse_proposals(content: str) -> dict[str, ColumnProposal]:
    """Pull the mapping object out of a model response.

    Tolerant of fences and surrounding prose, because even in JSON mode a model sometimes
    wraps its answer. A malformed response yields no proposals, which leaves the client's
    heuristic mapping intact and shows them the warning rather than a broken import.
    """
    return parse_mapping_json(content)


def _describe_llm_failure(exc: Exception) -> str:
    name = type(exc).__name__
    if "Unavailable" in name:
        return "The AI assistant is unreachable, so only the automatic column matching ran."
    return "The AI assistant returned something unexpected, so only automatic matching ran."


def _normalise(column: str) -> str:
    lowered = column.strip().lower()
    lowered = re.sub(r"[_\-/\\]+", " ", lowered)
    return " ".join(lowered.split())


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


# --- preview -----------------------------------------------------------------


async def build_preview(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    job: IngestionJob,
    parsed: ParsedFile,
    mapping: ColumnMapping,
    *,
    pack_entities: list[str],
) -> ImportPlan:
    """Work out what the import would do, without writing anything.

    Runs the same coercion and validation as the real import, so the numbers the client
    approves are the numbers they get. A preview that optimistically counts rows the
    import then rejects is worse than no preview.
    """
    warnings: list[str] = []
    entity_type = (mapping.entity_type or parsed.entity_hint or "").strip().lower()
    if not entity_type:
        entity_type = pack_entities[0] if pack_entities else "item"
    if pack_entities and entity_type not in pack_entities:
        warnings.append(
            f'"{entity_type}" is not one of this industry\'s types '
            f'({", ".join(pack_entities)}). Using it anyway.'
        )
        warnings.append(
            "The agent filters using this industry's field names, so check that the tags "
            "and location columns line up."
        )

    seen_refs: dict[str, int] = {}
    created = updated = 0
    rejected: list[RejectedRow] = []
    samples: list[dict[str, Any]] = []

    for row in parsed.rows:
        line = row.get("__line__", "?")
        try:
            coerced = coerce_row(row, mapping, entity_type=entity_type)
        except ValueError as exc:
            if len(rejected) < 50:
                rejected.append(RejectedRow(line=line, reason=str(exc)))
            continue

        reference = coerced.external_ref
        if reference:
            if reference in seen_refs:
                if len(rejected) < 50:
                    rejected.append(
                        RejectedRow(
                            line=line,
                            reason=f'duplicate ID "{reference}", first seen on line '
                            f"{seen_refs[reference]}",
                        )
                    )
                continue
            seen_refs[reference] = int(line) if str(line).isdigit() else 0

        if len(samples) < PREVIEW_ROWS:
            samples.append(coerced.to_preview_dict())

        if reference:
            existing = await _find_by_ref(session, tenant_id, entity_type, reference)
            if existing is not None:
                updated += 1
            else:
                created += 1
        else:
            created += 1

    if rejected:
        warnings.append(
            f"{len(rejected)} row(s) will be skipped. The first few reasons are shown."
        )
    if not any(entry.field == "name" for entry in mapping.columns.values()):
        warnings.append(
            "No column is mapped to Name, so imported items will have no title and the "
            "agent cannot talk about them."
        )

    return ImportPlan(
        job_id=job.id,
        entity_type=entity_type,
        mapping=mapping,
        total_rows=len(parsed.rows),
        samples=samples,
        warnings=warnings,
        rejected=rejected,
        created_estimate=created,
        updated_estimate=updated,
    )


def coerce_row(
    row: dict[str, str], mapping: ColumnMapping, *, entity_type: str
) -> CoercedRow:
    """Turn one spreadsheet row into a catalogue item's field values.

    Every failure raises `ValueError` with a message naming the column, because a client
    looking at 40 skipped rows needs to know which column to fix, not that "row 41 is
    invalid".
    """
    values: dict[str, Any] = {}
    attributes: dict[str, Any] = {}
    tags: list[str] = []
    contact: dict[str, Any] = {}
    location: dict[str, Any] = {}

    for column, mapped in mapping.columns.items():
        raw = row.get(column, "").strip()
        field_name = mapped.field
        if field_name == "ignore" or not raw:
            continue

        if field_name == "name":
            values["name"] = raw
        elif field_name == "headline":
            values["headline"] = raw
        elif field_name == "description":
            values["description"] = raw
        elif field_name == "external_ref":
            values["external_ref"] = raw
        elif field_name == "currency":
            values["currency"] = normalise_currency(raw)
        elif field_name in {"price_min", "price_max"}:
            low, high = parse_price_cell(raw, column)
            if low is not None:
                # A range in one column fills both bounds regardless of which price field
                # it was mapped to, so `Price` = "1200-1500" imports as a 1200-1500 range
                # instead of losing an end.
                if values.get("price_min") is None:
                    values["price_min"] = low
                if values.get("price_max") is None:
                    values["price_max"] = high
        elif field_name == "availability":
            state, detail = parse_availability(raw)
            values["availability_state"] = state
            if detail:
                attributes["availability"] = detail
        elif field_name == "tags":
            tags.extend(split_tags(raw))
        elif field_name == "location":
            location["area"] = raw
        elif field_name in {"phone", "whatsapp", "email", "url", "image_url"}:
            contact[field_name] = raw
        else:
            # Anything unmapped-but-approved goes into attributes rather than being
            # dropped. This is what lets a steel trader's "Thickness" and a clinic's
            # "Consultation fee" live in one table with no schema change per industry.
            attributes[field_name] = raw

    name = values.get("name")
    if not name:
        raise ValueError("no name: map a column to 'Name' or fill this row's name")

    # price_state is decided here, by the import, never by the model (app.md L66). A row
    # with a price is `live`; a row with "on request" is `on_request`, which makes the agent
    # offer a human handoff rather than quote a number it does not have.
    has_price = values.get("price_min") is not None or values.get("price_max") is not None
    values["price_state"]: PriceState = "live" if has_price else "on_request"

    values.setdefault("availability_state", "unknown")
    values["entity_type"] = entity_type
    # Collected while walking the columns, then handed to the row explicitly. Missing this
    # silently drops every tag, attribute, contact and location on the floor, which is
    # exactly the data the agent filters and answers from.
    values["attributes"] = attributes
    values["tags"] = tags
    values["contact"] = contact
    values["location"] = location

    return CoercedRow(**values)


async def _find_by_ref(
    session: AsyncSession, tenant_id: uuid.UUID, entity_type: str, reference: str
) -> CatalogItem | None:
    return (
        await session.execute(
            select(CatalogItem).where(
                CatalogItem.tenant_id == tenant_id,
                CatalogItem.entity_type == entity_type,
                CatalogItem.external_ref == reference,
            )
        )
    ).scalar_one_or_none()


def parse_price_cell(raw: str, column: str) -> tuple[float | None, float | None]:
    """Read a price cell into a `(low, high)` pair.

    Returns a pair rather than one number because "1,200 - 1,500" in a single `Price` column
    is a range, and keeping only the lower bound of it would show a client their cheapest
    room as the price of every room. Handles `₹1,200`, `Rs. 1,200 per night`, `1200-1500`,
    `1.2k`, `1.2k-1.5k`, `€45`.

    Returns `(None, None)` for "on request", "TBC" and similar rather than failing the row:
    those are normal values in a real spreadsheet and mean exactly what the schema's
    `on_request` state says.
    """
    lowered = raw.strip().lower()
    if not lowered or lowered in {"na", "n/a", "-", "--", "tbc", "tbd", "on request",
                                 "on_request", "enquire", "enquiry", "call", "varies"}:
        return None, None

    tokens = re.findall(r"(\d+(?:[.,]\d+)*)\s*([km]?)", lowered)
    if not tokens:
        raise ValueError(f'"{column}" contains no number: {raw!r}')

    numbers: list[float] = []
    for digits, suffix in tokens:
        try:
            number = float(digits.replace(",", ""))
        except ValueError as exc:  # pragma: no cover - the regex only matches numerics
            raise ValueError(f'"{column}" is not a number: {raw!r}') from exc
        if suffix.lower() == "k":
            number *= 1_000
        elif suffix.lower() == "m":
            number *= 1_000_000
        numbers.append(number)

    # "2 x 1200" is a multiplication, not a range from 2 to 1200. Only the per-unit price
    # is the item's price, so the count before the `x` is dropped.
    if re.search(r"\d\s*[x×*]\s*\d", lowered):
        return numbers[-1], numbers[-1]

    low, high = min(numbers), max(numbers)
    return low, high


def parse_price_pair(
    price_from: float | None, price_to: float | None, currency: str | None
) -> tuple[float | None, float | None, str]:
    """Reconcile the two price columns into `price_min`/`price_max` and a state.

    A client who puts 1500 in "Price" and nothing in "Price from" means that IS the price,
    so both bounds are set to it. One column filled is not ambiguous; it is the common case.
    """
    if price_from is not None and price_to is not None:
        low, high = (price_from, price_to) if price_from <= price_to else (price_to, price_from)
    elif price_to is not None:
        low = high = price_to
    elif price_from is not None:
        low = high = price_from
    else:
        return None, None, "on_request"
    return low, high, "live"


def normalise_currency(raw: str) -> str | None:
    """Map what a spreadsheet says to an ISO code.

    Falls back to None rather than guessing, because a wrong currency code is a wrong price
    shown to a customer, and the client's dashboard lets them set the tenant default.
    """
    token = raw.strip().lower().rstrip(".")
    if not token:
        return None
    mapping = {
        "inr": "INR", "rupee": "INR", "rupees": "INR", "rs": "INR",
        "₹": "INR", "lakh": "INR", "lakhs": "INR",
        "usd": "USD", "dollar": "USD", "dollars": "USD", "$": "USD",
        "eur": "EUR", "euro": "EUR", "euros": "EUR", "€": "EUR",
        "thb": "THB", "baht": "THB", "฿": "THB",
        "aed": "AED", "dirham": "AED", "dirhams": "AED",
        "gbp": "GBP", "pound": "GBP", "£": "GBP",
        "npr": "NPR", "pkr": "PKR", "bdt": "BDT", "lkr": "LKR",
        "idr": "IDR", "php": "PHP", "myr": "MYR", "sgd": "SGD", "aud": "AUD", "cad": "CAD",
    }
    if token in mapping:
        return mapping[token]
    upper = raw.strip().upper()
    return upper if len(upper) == 3 and upper.isalpha() else None


def parse_availability(raw: str) -> tuple[str, dict[str, Any]]:
    """Read availability from free text into a state plus detail.

    Anything not confidently positive or negative becomes `unknown`, which makes the agent
    offer a human handoff. Guessing "available" from a blank cell is how a client loses a
    booking they already had.
    """
    lowered = raw.strip().lower()
    if lowered in {"", "na", "n/a", "-", "--"}:
        return "unknown", {}

    number = re.search(r"\d+", lowered)
    if number:
        count = int(number.group())
        if any(word in lowered for word in ("room", "unit", "table", "seat", "slot", "bed")):
            return ("available" if count > 0 else "unavailable"), {"count": count}

    if any(word in lowered for word in ("unavailable", "sold out", "out of stock",
                                        "closed", "full", "not available")):
        return "unavailable", {"note": raw}
    if any(word in lowered for word in ("limited", "few", "last", "only", "sold")):
        return "limited", {"note": raw}
    if any(word in lowered for word in ("available", "in stock", "open", "yes", "free")):
        return "available", {"note": raw}
    return "unknown", {"note": raw}


def split_tags(raw: str) -> list[str]:
    """Split a tag cell into slugs.

    Handles commas, semicolons, pipes and slashes because every client's spreadsheet tool
    picks a different one, and each tag is lowercased with underscores so `Veg Only`,
    `veg-only` and `Veg_Only` are one tag rather than three that never match.
    """
    parts = re.split(r"[,;/|]", raw)
    out: list[str] = []
    seen: set[str] = set()
    for part in parts:
        tag = re.sub(r"[^a-z0-9\s_-]", "", part.strip().lower())
        tag = re.sub(r"[\s-]+", "_", tag).strip("_")
        if tag and tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


def build_search_text(row: Any) -> str:
    """Flatten an item into the blob matched by free-text search.

    Includes tags and location because those are how people describe things ("a riverside
    stay for four people") without using the exact words in the description.
    """
    parts = [row.name, row.headline or "", row.description or ""]
    parts.extend(row.tags)
    if row.location:
        parts.extend(str(value) for value in row.location.values())
    parts.extend(f"{key} {value}" for key, value in (row.attributes or {}).items())
    if row.contact:
        parts.extend(str(value) for value in row.contact.values() if value)
    return " ".join(part for part in parts if part)[:8000]


# --- write -------------------------------------------------------------------


async def commit_import(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    job: IngestionJob,
    parsed: ParsedFile,
    plan: ImportPlan,
    *,
    created_by: uuid.UUID | None,
    embeddings: EmbeddingClient | None = None,
    batch_size: int = 64,
) -> dict[str, Any]:
    """Write the rows the client approved.

    Upsert semantics keyed on `(tenant_id, entity_type, external_ref)`, so re-importing an
    updated spreadsheet updates rather than duplicates. That matters because clients
    re-export and re-upload; a tool that appended would quietly double their catalogue.
    """
    stats = {"created": 0, "updated": 0, "rejected": 0, "tagged": 0}
    rejected: list[RejectedRow] = []
    pending: list[CatalogItem] = []

    for row in parsed.rows:
        line = row.get("__line__", "?")
        try:
            coerced = coerce_row(row, plan.mapping, entity_type=plan.entity_type)
        except ValueError as exc:
            stats["rejected"] += 1
            if len(rejected) < 50:
                rejected.append(RejectedRow(line=line, reason=str(exc)))
            continue

        low, high, price_state = parse_price_pair(
            coerced.price_min, coerced.price_max, coerced.currency
        )
        slug = slugify(f"{plan.entity_type}-{coerced.name}")
        # Slugs are unique per tenant, so a client with two "Riverside Resort" rows must
        # not collide into one row on upsert by slug.
        slug = await _unique_slug(session, tenant_id, slug, coerced.external_ref)

        item = await _find_by_ref(
            session, tenant_id, plan.entity_type, coerced.external_ref
        ) if coerced.external_ref else None

        if item is None:
            item = CatalogItem(
                tenant_id=tenant_id,
                entity_type=plan.entity_type,
                slug=slug,
                external_ref=coerced.external_ref,
                embedding_state="pending",
            )
            session.add(item)
            stats["created"] += 1
        else:
            stats["updated"] += 1

        item.name = coerced.name
        item.headline = coerced.headline
        item.description = coerced.description
        item.attributes = {**(item.attributes or {}), **coerced.attributes}
        item.contact = {**(item.contact or {}), **coerced.contact}
        item.location = {**(item.location or {}), **coerced.location}
        item.price_min = low
        item.price_max = high
        item.price_state = price_state  # type: ignore[assignment]
        item.currency = coerced.currency
        item.availability_state = coerced.availability_state  # type: ignore[assignment]
        item.status = "active"
        item.is_published = True
        item.source = {
            "import_job_id": str(job.id),
            "filename": job.source_ref,
            "row": line,
        }
        if embeddings is None:
            # Not a silent failure: `embedding_state` stays `pending` and the readiness
            # check reports the catalogue as not searchable yet.
            item.embedding_state = "pending"
        else:
            item.embedding_state = "stale"

        await session.flush()

        tag_slugs = await ensure_tags(session, tenant_id, plan.entity_type, coerced.tags)
        if tag_slugs:
            await attach_tags(session, tenant_id, item.id, tag_slugs)
            stats["tagged"] += 1

        item.search_text = build_search_text(coerced)
        pending.append(item)

    job.status = "completed"
    job.total_rows = len(parsed.rows)
    job.processed_rows = len(parsed.rows)
    job.created_rows = stats["created"]
    job.updated_rows = stats["updated"]
    job.rejected_rows = stats["rejected"]
    job.column_mapping = plan.mapping.model_dump(mode="json")
    job.stats = {**stats, "rejected_samples": [r.model_dump() for r in rejected]}
    job.error = None
    await session.flush()

    return {"stats": stats, "rejected": rejected, "items": pending}


async def _unique_slug(
    session: AsyncSession, tenant_id: uuid.UUID, base: str, reference: str | None
) -> str:
    if await _find_by_slug(session, tenant_id, base) is None:
        return base
    if reference:
        with_ref = f"{base}-{slugify(reference)[:24]}"
        if await _find_by_slug(session, tenant_id, with_ref) is None:
            return with_ref
    for suffix in range(2, 50):
        candidate = f"{base[:180]}-{suffix}"
        if await _find_by_slug(session, tenant_id, candidate) is None:
            return candidate
    return f"{base[:170]}-{uuid.uuid4().hex[:8]}"


async def _find_by_slug(
    session: AsyncSession, tenant_id: uuid.UUID, slug: str
) -> CatalogItem | None:
    return (
        await session.execute(
            select(CatalogItem).where(
                CatalogItem.tenant_id == tenant_id, CatalogItem.slug == slug
            )
        )
    ).scalar_one_or_none()


async def ensure_tags(
    session: AsyncSession, tenant_id: uuid.UUID, entity_type: str, slugs: list[str]
) -> list[uuid.UUID]:
    """Create any missing tags and return all their ids.

    Synonyms are left empty here. They are meant to be learned from real queries and
    confirmed by a human, not invented at import time (app.md L72's "never auto-tune").
    """
    unique = [slug for slug in dict.fromkeys(slugs) if slug]
    if not unique:
        return []

    existing = (
        await session.execute(
            select(Tag.slug, Tag.id).where(
                Tag.tenant_id == tenant_id, Tag.slug.in_(unique)
            )
        )
    ).all()
    by_slug = {str(slug): tag_id for slug, tag_id in existing}

    for slug in unique:
        if slug in by_slug:
            continue
        tag = Tag(
            tenant_id=tenant_id,
            slug=slug,
            name=slug.replace("_", " ").title()[:128],
            entity_type=entity_type,
            synonyms=[],
        )
        session.add(tag)
        await session.flush()
        by_slug[slug] = tag.id

    return [by_slug[slug] for slug in unique]


async def attach_tags(
    session: AsyncSession, tenant_id: uuid.UUID, item_id: uuid.UUID, tag_ids: list[uuid.UUID]
) -> None:
    """Attach tags, skipping ones already attached.

    Deleting and re-adding would churn ids on every re-import; the skip keeps the join
    table stable, which matters because tag ids are referenced in evaluation cases.
    """
    existing = (
        await session.execute(
            select(CatalogItemTag.tag_id).where(
                CatalogItemTag.tenant_id == tenant_id,
                CatalogItemTag.item_id == item_id,
                CatalogItemTag.tag_id.in_(tag_ids),
            )
        )
    ).scalars().all()
    already = {tag_id for tag_id in existing}
    for tag_id in tag_ids:
        if tag_id in already:
            continue
        session.add(CatalogItemTag(tenant_id=tenant_id, item_id=item_id, tag_id=tag_id))
    await session.flush()


async def get_job(session: AsyncSession, tenant_id: uuid.UUID, job_id: uuid.UUID) -> IngestionJob:
    job = (
        await session.execute(
            select(IngestionJob).where(
                IngestionJob.tenant_id == tenant_id, IngestionJob.id == job_id
            )
        )
    ).scalar_one_or_none()
    if job is None:
        # 404 rather than 403: another tenant's job id must not be confirmed as existing.
        raise NotFound("import job", str(job_id))
    return job
