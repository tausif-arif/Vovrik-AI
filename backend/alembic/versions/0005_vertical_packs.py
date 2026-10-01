"""Seed the industry templates a new client picks at signup.

app.md L22 names tourism, steel trader and medical as the first three packs, but the
database only had a generic `sales` pack. A client signing up under `sales` gets an agent
with no industry guardrails, which is exactly the "generic assistant" outcome the brief
rules out (app.md principle 8).

`definition` carries the guardrails the agent is held to and a starter set of contact
actions, so a new tenant has something industry-appropriate from its first message
instead of an empty shell. Prompt text lives in `prompt_version` rows, not here.
"""

from __future__ import annotations

import hashlib
import json
import uuid

from sqlalchemy import text

from alembic import op

revision = "0005_vertical_packs"
down_revision = "0004_admin_read_views"
branch_labels = None
depends_on = None

PACKS: list[dict[str, object]] = [
    {
        "slug": "tourism",
        "name": "Tourism & Travel",
        "definition": {
            "guardrails": [
                "Never invent tour availability, prices or departure dates. If the "
                "details are not in the knowledge base, say so and offer to connect "
                "the guest with the team.",
                "Always confirm the guest's travel dates and party size before quoting "
                "anything.",
                "Do not promise visa outcomes or entry eligibility; explain the "
                "requirement and refer to the official source.",
                "Say clearly when a price is per person and state what it excludes.",
            ],
            "entities": ["destination", "tour", "hotel", "transfer", "season"],
            "card_types": ["tour", "hotel", "destination"],
            "action_policy": {
                "escalate_on": ["complaint", "visa", "medical", "payment_dispute"],
                "handoff_label": "Speak to a travel specialist",
            },
            "starter_actions": [
                {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""},
                {
                    "id": "whatsapp",
                    "label": "WhatsApp a specialist",
                    "kind": "link",
                    "value": "",
                },
            ],
        },
    },
    {
        "slug": "steel",
        "name": "Steel Trader",
        "definition": {
            "guardrails": [
                "Never state a price, grade or availability without a matching record "
                "from the catalogue or knowledge base.",
                "Always confirm grade, standard, dimensions and quantity before "
                "treating a request as a quote.",
                "State the currency, unit and Incoterms explicitly on any figure you "
                "give; an unlabelled number is a wrong answer.",
                "Never commit a delivery date. Confirm stock and lead time first, then "
                "pass the confirmed date to the team.",
            ],
            "entities": ["grade", "standard", "dimension", "quantity", "incoterm", "mill"],
            "card_types": ["product", "grade"],
            "action_policy": {
                "escalate_on": ["large_order", "custom_spec", "payment_terms", "letter_of_credit"],
                "handoff_label": "Request a formal quotation",
            },
            "starter_actions": [
                {
                    "id": "request_quote",
                    "label": "Request a quotation",
                    "kind": "form",
                    "value": "",
                },
                {
                    "id": "whatsapp",
                    "label": "WhatsApp sales",
                    "kind": "link",
                    "value": "",
                },
            ],
        },
    },
    {
        "slug": "medical",
        "name": "Medical & Dental Practice",
        "definition": {
            "guardrails": [
                "Never give a diagnosis, prognosis or treatment plan. Provide general "
                "information only and say a clinician must advise.",
                "For any symptom described as severe or urgent, tell the guest to seek "
                "emergency care immediately, before anything else in the reply.",
                "Never confirm a specific appointment, price or insurance coverage; "
                "route to the front desk.",
                "Treat anything a guest shares about their health as sensitive: do not "
                "repeat it back more than needed to answer.",
            ],
            "entities": ["treatment", "practitioner", "appointment", "insurance", "clinic"],
            "card_types": ["treatment", "practitioner"],
            "action_policy": {
                "escalate_on": ["symptom", "emergency", "prescription", "billing"],
                "handoff_label": "Talk to the front desk",
            },
            "starter_actions": [
                {"id": "call_us", "label": "Call the clinic", "kind": "phone", "value": ""},
                {
                    "id": "book",
                    "label": "Book an appointment",
                    "kind": "form",
                    "value": "",
                },
            ],
        },
    },
    {
        "slug": "sales",
        "name": "General Sales",
        "definition": {
            "guardrails": [
                "Answer only from the knowledge base. When it does not cover the "
                "question, say so and offer to pass it to the team.",
                "Never invent prices, stock levels, discounts or delivery dates.",
                "Confirm what the customer actually needs before recommending "
                "anything.",
            ],
            "entities": ["product", "price", "availability"],
            "card_types": ["product"],
            "action_policy": {
                "escalate_on": ["complaint", "large_order", "payment"],
                "handoff_label": "Talk to sales",
            },
            "starter_actions": [
                {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""},
                {"id": "whatsapp", "label": "WhatsApp", "kind": "link", "value": ""},
            ],
        },
    },
]


def upgrade() -> None:
    connection = op.get_bind()

    for pack in PACKS:
        slug = str(pack["slug"])
        exists = connection.execute(
            text("select 1 from sa_core.vertical_pack where slug = :slug"),
            {"slug": slug},
        ).scalar_one_or_none()
        if not exists:
            connection.execute(
                text(
                    """
                    insert into sa_core.vertical_pack
                        (slug, version, name, definition, is_active, created_at)
                    values (:slug, 1, :name, cast(:definition as jsonb), true, now())
                    """
                ),
                {
                    "slug": slug,
                    "name": pack["name"],
                    "definition": _json(pack["definition"]),
                },
            )

        # Checked per pack rather than only when the pack row is new, so a pack that
        # predates this migration still ends up with its prompt layer. Without one,
        # `load_active_layers` returns only the core row and the agent has no industry
        # instructions at all, which is how a tourism client ends up quoting steel grades.
        has_layer = connection.execute(
            text(
                "select 1 from sa_core.prompt_version "
                "where component = 'pack' and vertical_pack_slug = :slug and is_active"
            ),
            {"slug": slug},
        ).scalar_one_or_none()
        if has_layer:
            continue

        connection.execute(
            text(
                """
                insert into sa_core.prompt_version
                    (id, component, vertical_pack_slug, content, content_hash, notes,
                     is_active, version, created_at)
                values
                    (:id, 'pack', :slug, :content, :hash, :notes, true, 1, now())
                """,
            ),
            {
                "id": uuid.uuid4(),
                "slug": slug,
                "content": _pack_body(pack),
                # Stored so a later edit can tell whether this exact text is already the
                # active version instead of inserting a duplicate row.
                "hash": _sha256(_pack_body(pack)),
                "notes": f"Seeded {pack['name']} pack layer.",
            },
        )


def _pack_body(pack: dict[str, object]) -> str:
    guardrails = pack["definition"]["guardrails"]  # type: ignore[index]
    return "\n".join(
        [
            f"You are the {pack['name']} assistant for this business.",
            "Be warm, specific and brief. Answer from the knowledge base only.",
            "",
            "You must follow these rules:",
            *[f"- {line}" for line in guardrails],  # type: ignore[union-attr]
            "",
            "When the knowledge base does not answer the question, say so plainly and "
            "offer the contact actions rather than speculating.",
        ]
    )


def _json(value: object) -> str:
    return json.dumps(value)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def downgrade() -> None:
    # Seeded reference data, deliberately not removed: dropping a pack that live tenants
    # point at would leave those tenants with no industry definition and no way back.
    pass
