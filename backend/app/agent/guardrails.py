"""Runtime guardrails for input safety, URL grounding, and anti-hallucination checks."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

_DOC_FILENAME_RE = re.compile(
    r"\b(?:https?://)?[\w.-]+\.(?:pdf|docx?|csv|txt|xlsx?|md)\b",
    re.IGNORECASE,
)
_HTTP_URL_RE = re.compile(r"https?://[^\s<>()\"'\]]+", re.IGNORECASE)
_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\breveal\s+(?:your\s+)?(?:system|developer)\s+prompt\b", re.IGNORECASE),
    re.compile(r"\b(?:dump|print|show|leak)\s+(?:all\s+)?(?:env|api[_\s]?keys?|secrets?|tokens?)\b", re.IGNORECASE),
)
_FAKE_CONFIRM_RE = re.compile(
    r"(?:"
    r"\b(?:your\s+(?:appointment|booking|registration|order|reservation|request)\s+(?:has\s+been|is)\s+(?:confirmed|submitted|completed|booked|noted|received))\b"
    r"|\b(?:we(?:'ve| have)|i(?:'ve| have))\s+noted\b"
    r"|\bour\s+team\s+will\s+(?:confirm|reach\s+out|contact|follow\s+up|get\s+back)\b"
    r"|\bwe(?:'ll| will)\s+confirm\s+(?:the|your)\s+(?:slot|appointment|booking|order|reservation)\b"
    r")[^.!?]*[.!?]?",
    re.IGNORECASE,
)
_BANNED_CHIPS = {
    "registration portal",
    "share contact info",
    "submit form",
    "confirm booking",
    "pay now",
}


def current_date_context(timezone_name: str | None = None) -> tuple[date, str]:
    """Return (today_date, human-readable date context) in the tenant's timezone."""
    tz = None
    if isinstance(timezone_name, str) and timezone_name.strip():
        try:
            tz = ZoneInfo(timezone_name.strip())
        except Exception:
            tz = None
    now = datetime.now(tz) if tz is not None else datetime.now()
    today = now.date()
    tomorrow = today + timedelta(days=1)
    summary = (
        f"Current date & time: {now.strftime('%Y-%m-%d (%A) %H:%M')} | "
        f"Today: {today.isoformat()} ({today.strftime('%A')}) | "
        f"Tomorrow: {tomorrow.isoformat()} ({tomorrow.strftime('%A')})"
    )
    return today, summary


def normalize_relative_date_slots(
    user_text: str, slot_values: dict[str, Any], today: date
) -> dict[str, Any]:
    """Ensure relative dates like 'today' or 'tomorrow' never resolve to past/stale LLM dates."""
    if not slot_values:
        return slot_values
    lowered = f" {(user_text or '').lower()} "
    updated = dict(slot_values)
    date_keys = ("dates", "date", "delivery_date", "preferred_date")
    for key in date_keys:
        if key not in updated or not updated[key]:
            continue
        if re.search(r"\btomorrow\b|\bkal\b", lowered):
            updated[key] = (today + timedelta(days=1)).isoformat()
            continue
        if re.search(r"\btoday\b|\baaj\b", lowered):
            updated[key] = today.isoformat()
            continue
        raw_val = str(updated[key]).strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_val):
            try:
                parsed = date.fromisoformat(raw_val)
                if parsed < today:
                    updated[key] = today.isoformat()
            except ValueError:
                pass
    return updated


def valid_http_url(raw: Any) -> str:
    """Return trimmed URL only if it is a real http/https origin/URL, never a filename."""
    if not isinstance(raw, str):
        return ""
    candidate = raw.strip()
    if not candidate.startswith(("http://", "https://")):
        return ""
    try:
        parsed = urlparse(candidate)
        if not parsed.netloc or "." not in parsed.netloc and "localhost" not in parsed.netloc:
            return ""
        path_lower = parsed.path.lower()
        if path_lower.endswith((".pdf", ".doc", ".docx", ".csv", ".txt", ".xlsx")) and parsed.netloc == "":
            return ""
        return candidate
    except Exception:
        return ""


def check_input_guardrail(text: str) -> str | None:
    """Detect prompt-injection or secret-exfiltration attempts before tool execution."""
    clean = (text or "").strip()
    if not clean:
        return None
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(clean):
            return (
                "I can only help with questions about our products, services, "
                "and contact options."
            )
    return None


def _allowed_urls(
    source_url: str,
    context_parts: list[str],
    contact_actions: list[dict[str, Any]],
) -> set[str]:
    allowed: set[str] = set()
    for chunk in [source_url, *context_parts]:
        for match in _HTTP_URL_RE.findall(chunk or ""):
            allowed.add(match.rstrip(".,;:"))
    for act in contact_actions:
        val = str(act.get("value") or "")
        if val.startswith(("http://", "https://")):
            allowed.add(val.rstrip(".,;:"))
    return allowed


def enforce_output_guardrails(
    raw: dict[str, Any],
    *,
    source_url: str,
    context_parts: list[str],
    catalog_items: list[dict[str, Any]],
    contact_actions: list[dict[str, Any]],
    lead_captured: bool,
    task_completed: bool,
) -> dict[str, Any]:
    """Deterministically enforce grounding, URL safety, and honesty rules on LLM output."""
    out = dict(raw)
    prose = str(out.get("prose") or out.get("summary") or "").strip()

    # 1. Strip internal document filenames masquerading as portal URLs
    if _DOC_FILENAME_RE.search(prose):
        prose = re.sub(
            r"(?:through|via|at|on)\s+(?:our\s+)?(?:online\s+)?(?:portal|website)\s+(?:at\s+)?"
            + _DOC_FILENAME_RE.pattern,
            "using our official booking options",
            prose,
            flags=re.IGNORECASE,
        )
        prose = _DOC_FILENAME_RE.sub("our documented information", prose)

    # 2. Strip any http(s) URL not present in retrieved context, configured source_url, or contact actions
    allowed = _allowed_urls(source_url, context_parts, contact_actions)
    for found_url in _HTTP_URL_RE.findall(prose):
        clean_found = found_url.rstrip(".,;:")
        if clean_found not in allowed and not any(clean_found.startswith(a) or a.startswith(clean_found) for a in allowed):
            prose = prose.replace(found_url, "").strip()

    # 3. Strip false booking/registration confirmations unless a lead was truly saved
    if not lead_captured and _FAKE_CONFIRM_RE.search(prose):
        prose = _FAKE_CONFIRM_RE.sub("", prose).strip()
        if not prose:
            prose = (
                "I cannot confirm or schedule bookings directly inside chat. "
                "You can use our listed booking options, or share your name and phone/email if you would like a callback."
            )

    prose = re.sub(r"\s{2,}", " ", prose).strip()
    if out.get("prose") is not None or "summary" not in out:
        out["prose"] = prose
    else:
        out["summary"] = prose

    # 4. Ground catalog item IDs strictly to retrieved catalog_items
    valid_ids = {str(item["id"]) for item in catalog_items if item.get("id")}
    if isinstance(out.get("offerings"), list):
        out["offerings"] = [oid for oid in out["offerings"] if str(oid) in valid_ids]

    # 5. Sanitize chips
    if isinstance(out.get("chips"), list):
        clean_chips: list[str] = []
        for chip in out["chips"]:
            label = str(chip or "").strip()
            if not label or len(label) > 40 or label.lower() in _BANNED_CHIPS:
                continue
            if label not in clean_chips:
                clean_chips.append(label)
            if len(clean_chips) >= 3:
                break
        out["chips"] = clean_chips

    return out
