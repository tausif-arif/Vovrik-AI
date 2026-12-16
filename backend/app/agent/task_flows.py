"""Task flow definitions — pure configuration, no control flow.

A task defines:
  - Which slots are needed before a result can be produced.
  - Which slots are required (must be filled) vs optional (offered as refinement).
  - How to ask for each slot (one question, specific widget type).
  - The chip options for multi-select slots (displayed by the widget natively).

Tasks live here so a new vertical pack or a tenant override only needs a config
change, not a code change.  The graph reads these and drives a single slot-filling
state machine — no if/else chains per task.

Override at tenant level: add a ``task_flows`` key to ``tenant.settings`` (JSONB).
Any task listed there **replaces** the corresponding entry from this module; tasks
not listed inherit the pack default.

Example tenant override (in seed or admin panel):
  {
    "task_flows": {
      "plan_visit": {
        "interests": {
          "chip_options": ["Sangken festival", "Birdwatching", "Tea garden walk"]
        }
      }
    }
  }
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Slot type constants
# ---------------------------------------------------------------------------
SLOT_NUMBER = "number"
SLOT_MULTI_SELECT = "multi_select"
SLOT_SINGLE_SELECT = "single_select"
SLOT_TEXT = "text"
SLOT_DATE_RANGE = "date_range"

# ---------------------------------------------------------------------------
# Default task flow pack — tourism vertical
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Built-in Task Flow Templates (Reusable Starter Presets)
# ---------------------------------------------------------------------------

BUILTIN_TASK_TEMPLATES: dict[str, dict[str, Any]] = {
    # ------------------------------------------------------------------
    # plan_visit (Tourism / Travel template)
    # ------------------------------------------------------------------
    "plan_visit": {
        "display_name": "Plan my visit",
        "trigger_chips": ["plan", "Plan my visit", "plan my trip", "plan visit"],
        "required_slots": ["interests", "days"],
        "optional_slots": ["dates", "group", "budget"],
        "result_type": "itinerary",
        "slots": {
            "interests": {
                "type": SLOT_MULTI_SELECT,
                "display_name": "What interests you?",
                "question": "What kind of experiences are you looking for? Pick as many as you like 👇",
                "chip_options": [
                    "Nature & wildlife",
                    "Culture & heritage",
                    "Adventure & trekking",
                    "Festivals & events",
                    "Spirituality & temples",
                    "Food & local cuisine",
                    "Photography",
                    "Relax & unwind",
                ],
                "min_select": 1,
            },
            "days": {
                "type": SLOT_NUMBER,
                "display_name": "How many days?",
                "question": "How many days are you planning for your visit?",
                "widget": "stepper",
                "min": 1,
                "max": 14,
                "default": 3,
            },
            "dates": {
                "type": SLOT_DATE_RANGE,
                "display_name": "When are you visiting?",
                "question": "Do you have specific dates in mind? (Helps check seasonal availability)",
                "optional": True,
            },
            "group": {
                "type": SLOT_TEXT,
                "display_name": "Who is coming?",
                "question": "Who are you travelling with? (solo, couple, family, group?)",
                "optional": True,
            },
            "budget": {
                "type": SLOT_SINGLE_SELECT,
                "display_name": "Budget range",
                "question": "What is your daily budget range per person?",
                "chip_options": [
                    "Budget",
                    "Mid-range",
                    "Comfortable",
                ],
                "optional": True,
            },
        },
        "refinement_chips": [
            {"id": "more_adventure", "label": "More adventure"},
            {"id": "slower_pace", "label": "Slower pace"},
            {"id": "add_stay", "label": "Add a stay"},
            {"id": "share_whatsapp", "label": "Share on WhatsApp", "kind": "action"},
        ],
    },

    # ------------------------------------------------------------------
    # find_stay (Accommodation template)
    # ------------------------------------------------------------------
    "find_stay": {
        "display_name": "Find a place to stay",
        "trigger_chips": ["stay", "Find a place to stay", "accommodation", "hotel", "homestay"],
        "required_slots": ["dates"],
        "optional_slots": ["budget", "group", "vibe"],
        "result_type": "cards",
        "slots": {
            "dates": {
                "type": SLOT_DATE_RANGE,
                "display_name": "When are you visiting?",
                "question": "When are you planning to stay? (check-in and check-out dates)",
            },
            "budget": {
                "type": SLOT_SINGLE_SELECT,
                "display_name": "Budget per night",
                "question": "What is your budget per night?",
                "chip_options": [
                    "Budget",
                    "Mid-range",
                    "Premium",
                ],
                "optional": True,
            },
            "group": {
                "type": SLOT_TEXT,
                "display_name": "Travelling with?",
                "question": "Who is joining you? (solo, couple, family, senior travellers?)",
                "optional": True,
            },
            "vibe": {
                "type": SLOT_MULTI_SELECT,
                "display_name": "Preferences",
                "question": "Any specific preferences?",
                "chip_options": [
                    "Central location",
                    "Quiet / scenic",
                    "Family-friendly",
                ],
                "optional": True,
            },
        },
        "refinement_chips": [
            {"id": "cheaper_option", "label": "Cheaper options"},
            {"id": "more_options", "label": "Show more"},
            {"id": "contact_stay", "label": "Help me book", "kind": "action"},
        ],
    },

    # ------------------------------------------------------------------
    # book_appointment (Clinic / Doctor / Salon / Consultation template)
    # ------------------------------------------------------------------
    "book_appointment": {
        "display_name": "Book an appointment",
        "trigger_chips": ["appointment", "Book an appointment", "see a doctor", "book appointment", "consultation"],
        "required_slots": ["service", "dates"],
        "optional_slots": ["notes"],
        "result_type": "contact_actions",
        "slots": {
            "service": {
                "type": SLOT_SINGLE_SELECT,
                "display_name": "What do you need?",
                "question": "What service or doctor would you like an appointment for?",
                "chip_options": [],
            },
            "dates": {
                "type": SLOT_DATE_RANGE,
                "display_name": "Preferred date",
                "question": "When would you like to come in?",
            },
            "notes": {
                "type": SLOT_TEXT,
                "display_name": "Anything else?",
                "question": "Anything else our team should know before your appointment?",
                "optional": True,
            },
        },
        "refinement_chips": [
            {"id": "reschedule", "label": "Reschedule"},
            {"id": "contact_team", "label": "Contact us"},
        ],
    },

    # ------------------------------------------------------------------
    # request_quote (B2B / Wholesale / Manufacturing / Custom order)
    # ------------------------------------------------------------------
    "request_quote": {
        "display_name": "Request a quote",
        "trigger_chips": ["quote", "Request a quote", "pricing", "bulk order", "get quote"],
        "required_slots": ["product", "quantity"],
        "optional_slots": ["delivery_date", "notes"],
        "result_type": "contact_actions",
        "slots": {
            "product": {
                "type": SLOT_SINGLE_SELECT,
                "display_name": "Product",
                "question": "Which product or material are you interested in?",
                "chip_options": [],
            },
            "quantity": {
                "type": SLOT_NUMBER,
                "display_name": "Quantity",
                "question": "What quantity do you need?",
                "widget": "stepper",
                "min": 1,
                "max": 10000,
                "default": 1,
            },
            "delivery_date": {
                "type": SLOT_DATE_RANGE,
                "display_name": "Delivery date",
                "question": "Do you have a target delivery date?",
                "optional": True,
            },
            "notes": {
                "type": SLOT_TEXT,
                "display_name": "Specifications",
                "question": "Any specific specifications, grades, or requirements?",
                "optional": True,
            },
        },
        "refinement_chips": [
            {"id": "another_quote", "label": "Request another item"},
            {"id": "contact_sales", "label": "Speak with sales"},
        ],
    },
}

# Alias for backward compatibility with existing tests
TOURISM_TASK_FLOWS = BUILTIN_TASK_TEMPLATES


def _slugify_key(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in value.strip().lower())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "task"


_EXTERNAL_FORM_FIELDS = frozenset({
    "age",
    "gender",
    "sex",
    "dob",
    "date_of_birth",
    "birth_date",
    "aadhaar",
    "passport",
    "pan",
    "id_number",
    "card",
    "payment",
    "cvv",
    "otp",
    "password",
    "t_shirt_size",
    "shirt_size",
    "emergency_contact",
    "blood_group",
})


def build_dynamic_task_flows(
    customer_tasks: list[Any] | None,
    required_information: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Convert discovered generic customer tasks into config-driven task flows.

    Skips external registration/checkout forms and sensitive personal KYC fields
    when no payment/registration API integration exists.
    """
    flows: dict[str, dict[str, Any]] = {}
    if not customer_tasks:
        return flows

    req_map = required_information if isinstance(required_information, dict) else {}
    for raw_task in customer_tasks:
        if isinstance(raw_task, str):
            task_title = raw_task.strip()
            task_fields = req_map.get(task_title) or req_map.get(_slugify_key(task_title)) or []
        elif isinstance(raw_task, dict):
            task_title = str(raw_task.get("name") or raw_task.get("label") or raw_task.get("title") or "").strip()
            task_fields = raw_task.get("required_fields") or raw_task.get("fields") or req_map.get(task_title) or []
        else:
            continue

        if not task_title or not isinstance(task_fields, list) or not task_fields:
            continue

        task_id = _slugify_key(task_title)
        if any(k in task_id for k in ("checkout", "payment", "pay_fee", "pay_online")):
            continue
        lower_fields = {_slugify_key(str(f)) for f in task_fields}
        if lower_fields & _EXTERNAL_FORM_FIELDS and any(
            k in task_id for k in ("register", "registration", "signup", "sign_up", "apply", "enroll")
        ):
            continue

        slots: dict[str, dict[str, Any]] = {}
        required_slots: list[str] = []
        for field in task_fields[:6]:
            field_label = str(field).strip()
            if not field_label:
                continue
            slot_id = _slugify_key(field_label)
            if slot_id in slots or slot_id in _EXTERNAL_FORM_FIELDS:
                continue
            required_slots.append(slot_id)
            lower_f = field_label.lower()
            slot_type = SLOT_DATE_RANGE if any(k in lower_f for k in ("date", "when", "day", "schedule")) else (
                SLOT_NUMBER if any(k in lower_f for k in ("quantity", "qty", "count", "guests", "tickets", "people")) else SLOT_TEXT
            )
            slot_def: dict[str, Any] = {
                "type": slot_type,
                "display_name": field_label,
                "question": f"Could you share your {field_label.lower()}?",
            }
            if slot_type == SLOT_NUMBER:
                slot_def["widget"] = "stepper"
                slot_def["min"] = 1
                slot_def["max"] = 1000
                slot_def["default"] = 1
            slots[slot_id] = slot_def

        if not required_slots:
            continue

        flows[task_id] = {
            "display_name": task_title,
            "trigger_chips": [task_title, task_id.replace("_", " ")],
            "required_slots": required_slots,
            "optional_slots": [],
            "result_type": "summary",
            "slots": slots,
            "refinement_chips": [
                {"id": "ask_another", "label": "Ask another question"},
                {"id": "contact_team", "label": "Talk to our team", "kind": "action"},
            ],
        }
    return flows


def get_task_flows(tenant_settings: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the task flow configurations for a tenant.

    Hierarchy:
    1. Tenant explicit flows (`task_flows` JSONB) — always respected.
    2. Explicit vertical starter pack (`tourism`, `clinic`, `b2b`/`steel`), when matching.
    3. Empty `{}` fallback ONLY for unconfigured test fixtures (`tenant_settings == {}`),
       never leaking unrelated industry flows (like tourism/clinic) into arbitrary
       configured businesses (events, retail, general services, etc.).
    """
    custom_flows: dict[str, Any] = tenant_settings.get("task_flows") or {}
    vertical = (
        tenant_settings.get("vertical_pack_slug")
        or tenant_settings.get("vertical_pack")
        or tenant_settings.get("business_type")
        or ""
    ).strip().lower()

    if any(t in vertical for t in ("tourism", "travel", "hospitality")):
        base = {
            "plan_visit": _deep_copy(BUILTIN_TASK_TEMPLATES["plan_visit"]),
            "find_stay": _deep_copy(BUILTIN_TASK_TEMPLATES["find_stay"]),
        }
    elif any(t in vertical for t in ("clinic", "doctor", "health", "salon")):
        base = {
            "book_appointment": _deep_copy(BUILTIN_TASK_TEMPLATES["book_appointment"]),
        }
    elif any(t in vertical for t in ("b2b", "manufacturing", "steel", "wholesale")):
        base = {
            "request_quote": _deep_copy(BUILTIN_TASK_TEMPLATES["request_quote"]),
        }
    elif not vertical:
        # Unconfigured test fixture or explicit task_flows override without a vertical
        base = {k: _deep_copy(v) for k, v in BUILTIN_TASK_TEMPLATES.items()}
    else:
        # Generic tenant: never inject unrelated vertical templates (e.g. tourism into an event)
        base = {}

    # Merge any tenant overrides or custom tasks
    for task_id, task_override in custom_flows.items():
        if not isinstance(task_override, dict):
            continue
        if task_id not in base:
            base[task_id] = _deep_copy(task_override)
            continue
        task = base[task_id]
        for slot_id, slot_override in task_override.items():
            if slot_id == "slots" and isinstance(slot_override, dict):
                for sname, sval in slot_override.items():
                    if sname in task.get("slots", {}):
                        task["slots"][sname].update(sval)
                    else:
                        task["slots"][sname] = _deep_copy(sval)
            else:
                task[slot_id] = _deep_copy(slot_override)

    return base


def task_for_trigger(chip_id: str, tenant_settings: dict[str, Any]) -> str | None:
    """Return the task_id triggered by a chip id or label, or None."""
    flows = get_task_flows(tenant_settings)
    for task_id, task in flows.items():
        triggers = [t.lower() for t in task.get("trigger_chips", [])]
        if chip_id.lower() in triggers:
            return task_id
    return None


def next_missing_slot(
    task_id: str,
    slot_state: dict[str, Any],
    tenant_settings: dict[str, Any],
) -> tuple[str, dict[str, Any]] | None:
    """Return (slot_name, slot_definition) for the first unfilled required slot.

    Returns None when all required slots are filled — that is the signal to produce
    the result.  Optional slots are never returned here; they are offered as
    refinement chips after the result.
    """
    flows = get_task_flows(tenant_settings)
    task = flows.get(task_id)
    if not task:
        return None
    for slot_name in task["required_slots"]:
        if slot_name not in slot_state or slot_state[slot_name] is None:
            slot_def = task["slots"].get(slot_name, {})
            return slot_name, slot_def
    return None


def _deep_copy(obj: Any) -> Any:
    """Minimal deep copy — avoids importing copy at module load time."""
    if isinstance(obj, dict):
        return {k: _deep_copy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deep_copy(v) for v in obj]
    return obj
