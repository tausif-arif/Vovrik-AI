"""Read client-supplied documents into plain text.

A client should not have to export their PDF to text by hand. This turns the formats
they actually have (PDF, CSV, plain text, markdown, JSON) into text, and is deliberately
strict: it raises rather than returning a half-parsed document, because a document that
silently lost most of its pages indexes as confidently as one that read fully, and the
client has no way to tell the difference.

PDF notes: text-layer only. A scanned or photographed PDF has no text layer to read, and
this reports that clearly instead of indexing an empty file that makes the agent claim it
knows nothing while reporting the upload as successful.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

from app.errors import ValidationFailed

# Refuse anything bigger up front. A 20 MB PDF is a scanning job, not a policy document,
# and streaming it into memory on the API server is how one upload takes the app down.
MAX_BYTES = 12 * 1024 * 1024

TEXT_SUFFIXES = frozenset({".txt", ".md", ".markdown", ".rst", ".log", ".text"})

SUPPORTED_SUFFIXES = TEXT_SUFFIXES | {".pdf", ".csv", ".tsv", ".json", ".html", ".htm"}

SUPPORTED_HINT = (
    "Upload a PDF, CSV, spreadsheet export, Word or Markdown file, or paste the text "
    "directly."
)


@dataclass(frozen=True)
class Extracted:
    title: str
    text: str
    source_type: str
    pages: int | None = None


def extract(filename: str, data: bytes) -> Extracted:
    """Turn an uploaded file into indexable text.

    Raises `ValidationFailed` for anything it cannot read. The message says what to do
    instead, because "unsupported file" without a next step just stalls onboarding.
    """
    if not data:
        raise ValidationFailed("That file is empty.")
    if len(data) > MAX_BYTES:
        raise ValidationFailed(
            f"That file is larger than {MAX_BYTES // (1024 * 1024)}MB. "
            "Split it into smaller documents and upload them separately."
        )

    name = (filename or "").strip()
    suffix = _suffix(name)

    if suffix == ".pdf":
        return _pdf(name, data)
    if suffix in {".csv", ".tsv"}:
        return _csv(name, data, delimiter="\t" if suffix == ".tsv" else ",")
    if suffix == ".json":
        return _json(name, data)
    if suffix in {".html", ".htm"}:
        return _html(name, data)
    if suffix in TEXT_SUFFIXES or suffix == "":
        return _plain(name, data)

    raise ValidationFailed(
        f"Cannot read '{suffix}' files. {SUPPORTED_HINT}"
    )


def _suffix(name: str) -> str:
    if "." not in name:
        return ""
    return f".{name.rsplit('.', 1)[1].strip().lower()}"


def _decode(data: bytes, name: str) -> str:
    """Decode bytes as text, tolerating the encodings real exports arrive in."""
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValidationFailed(
        f"Could not read the text encoding of '{name}'. Re-save it as UTF-8 or PDF."
    )


def _plain(name: str, data: bytes) -> Extracted:
    text = _decode(data, name).strip()
    if len(text) < 20:
        raise ValidationFailed(
            "That document has almost no text in it. If it is a scanned or image-only "
            "PDF, the text has to be extracted before it can be used."
        )
    return Extracted(title=_title(name), text=text, source_type="document")


def _pdf(name: str, data: bytes) -> Extracted:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
    except (PdfReadError, OSError, ValueError) as exc:
        raise ValidationFailed(
            "That PDF could not be opened. If it is password protected, remove the "
            "password and upload it again."
        ) from exc

    if getattr(reader, "is_encrypted", False):
        # pypdf can often decrypt with an empty password; otherwise say so plainly.
        try:
            if reader.decrypt("") == 0:
                raise ValidationFailed(
                    "That PDF is password protected. Remove the password and upload it "
                    "again."
                )
        except ValidationFailed:
            raise
        except Exception as exc:  # pragma: no cover - library-specific failure modes
            raise ValidationFailed(
                "That PDF is password protected and could not be read."
            ) from exc

    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n\n".join(part.strip() for part in pages if part.strip()).strip()

    if not text:
        raise ValidationFailed(
            "That PDF has no selectable text — it looks like a scan or a photo of a "
            "document. Run it through text extraction first, or paste the text "
            "directly."
        )
    if len(text) < 20:
        raise ValidationFailed("That PDF contains almost no text.")

    return Extracted(
        title=_title(name),
        text=text,
        source_type="pdf",
        pages=len(reader.pages),
    )


def _csv(name: str, data: bytes, *, delimiter: str) -> Extracted:
    """Flatten a spreadsheet into lines the agent can actually search.

    Rows become `header: value` pairs rather than raw CSV. A question like "what is the
    price of item 4" then matches the same words a human would use, instead of having to
    line up column positions.
    """
    text = _decode(data, name)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",\t;|")
        delimiter = dialect.delimiter
    except csv.Error:
        # A single-column file confuses the sniffer; the caller's guess is fine.
        pass

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ValidationFailed("That spreadsheet is empty.") from exc

    header = [column.strip() or f"Column {index + 1}" for index, column in enumerate(header)]
    lines: list[str] = []
    for row_number, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        pairs = [
            f"{header[index] if index < len(header) else f'Column {index + 1}'}: {cell.strip()}"
            for index, cell in enumerate(row)
            if cell.strip()
        ]
        if pairs:
            lines.append(f"Row {row_number} — " + "; ".join(pairs))

    if not lines:
        raise ValidationFailed("That spreadsheet has a header but no rows.")

    # The header row goes into the text too: "how many columns are price" is answered by
    # having the column names in the indexed content.
    return Extracted(
        title=_title(name),
        text="Columns: " + ", ".join(header) + "\n" + "\n".join(lines),
        source_type="spreadsheet",
    )


def _json(name: str, data: bytes) -> Extracted:
    try:
        payload = json.loads(_decode(data, name))
    except json.JSONDecodeError as exc:
        raise ValidationFailed(f"That JSON file is not valid JSON: {exc.msg}.") from exc

    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if len(text.strip()) < 20:
        raise ValidationFailed("That JSON file is empty.")
    return Extracted(title=_title(name), text=text, source_type="json")


def _html(name: str, data: bytes) -> Extracted:
    """Strip a saved web page down to its readable text.

    A regex-based strip rather than a full parser on purpose: the input is a client's
    saved page, not hostile markup, and a dependency that itself needs sanitising would be
    a worse trade. Scripts, styles, and the obvious structural tags go; what remains is
    flattened text.
    """
    import html as html_module
    import re

    raw = _decode(data, name)
    without_noise = re.sub(
        r"<(script|style|noscript|svg|head)\b[^>]*>.*?</\1>",
        " ",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Block-level tags become newlines so paragraphs do not merge into one run-on line.
    with_breaks = re.sub(r"<br\s*/?>", "\n", without_noise, flags=re.IGNORECASE)
    with_breaks = re.sub(
        r"</(p|div|li|tr|h[1-6]|section|article)>",
        "\n",
        with_breaks,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(r"<[^>]+>", " ", with_breaks)
    text = html_module.unescape(stripped)

    lines = [" ".join(line.split()) for line in text.splitlines()]
    text = "\n".join(line for line in lines if line).strip()

    if len(text) < 20:
        raise ValidationFailed(
            "That page had no readable text. It may be built entirely from JavaScript, "
            "so paste the text directly instead."
        )
    return Extracted(title=_title(name), text=text, source_type="url")


def _title(name: str) -> str:
    """A human title from a filename.

    `product-pricing_Q3-2024.pdf` becomes "Product pricing Q3 2024" rather than the raw
    filename, because this string is what the client sees in their knowledge list and in
    the agent's citations.
    """
    base = name.rsplit("/", 1)[-1]
    for suffix in SUPPORTED_SUFFIXES:
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
            break
    cleaned = base.replace("_", " ").replace("-", " ").replace("+", " ").strip()
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return "Untitled document"
    return cleaned[:1].upper() + cleaned[1:]


def title_from_url(url: str) -> str:
    """A readable title for an imported page, from the URL itself.

    Deliberately not fetched: the page title is only a label, and fetching here would
    double the requests and fail the import for a cosmetic difference.
    """
    from urllib.parse import urlparse

    path = urlparse(url).path.rstrip("/")
    segment = path.rsplit("/", 1)[-1] if path else urlparse(url).netloc
    segment = _title(segment or "Imported page")
    host = urlparse(url).netloc.replace("www.", "")
    return f"{segment} — {host}" if host and host not in segment else segment
