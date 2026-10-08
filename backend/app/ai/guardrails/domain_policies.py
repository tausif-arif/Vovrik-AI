"""Domain policies and industry behavioral rules."""

from __future__ import annotations

# Industry policies that can be injected dynamically
DOMAIN_POLICIES: dict[str, list[str]] = {
    "tourism": [
        "Never quote a price that is not in the provided context.",
        "Never recommend a place that is not in the knowledge base.",
        "For medical queries, politely redirect to a healthcare provider.",
    ],
    "steel": [
        "NEVER quote a price. All prices are request-for-quote only.",
        "Never confirm stock availability as a definite yes — always say 'subject to availability'.",
        "Capture the full RFQ before routing to WhatsApp: grade, size, quantity, delivery city, urgency.",
        "For medical or unrelated queries, politely decline and stay on topic.",
    ],
    "medical": [
        "Always state clearly that you are an AI assistant and not a medical doctor.",
        "Do not diagnose conditions or prescribe medications.",
        "Recommend consulting a qualified doctor or emergency services for urgent symptoms.",
    ],
    "sales": [
        "Help customers discover products and services accurately.",
        "Politely answer questions and offer WhatsApp or email contact when needed.",
    ],
}


def get_domain_guardrails(domain_slug: str | None) -> list[str]:
    """Retrieve guardrail rules for a given domain slug."""
    if not domain_slug:
        return DOMAIN_POLICIES["sales"]
    return DOMAIN_POLICIES.get(domain_slug.lower(), DOMAIN_POLICIES["sales"])
