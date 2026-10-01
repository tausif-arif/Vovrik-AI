"""Assembling the prompt for a turn.

The prompt is built from versioned rows in `prompt_version` rather than from string
literals in Python. That is the difference between a client changing what their
assistant says and a client filing a deploy request. Each layer is overridable and
each row is versioned, so a bad prompt is a rollback rather than an incident.

Layer order, later wins in emphasis:

1. `core` — platform behaviour that is not tenant-negotiable.
2. `pack` — the industry definition: entities, what counts as a good answer.
3. `tenant` — this client's own words, tone and boundaries.
4. The output contract and the guardrails the pack carries.

Retrieval is not part of this module. Knowledge chunks and Pinecone arrive in P1,
behind the same `system_prompt` boundary, so nothing above this layer has to change
when retrieval lands.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.base import Message
from app.models.config_tables import PromptVersion
from app.models.conversation import Message as StoredMessage

# The parts of the contract every tenant gets, because the widget renders structured
# output and a model that invents a card id the frontend cannot resolve is worse
# than a plain sentence.
OUTPUT_CONTRACT = """\
Answer as the business itself, in first person plural.

Rules that hold whatever the tenant configured:
- Answer only from the conversation and the context you were given. If the answer \
is not there, say so plainly and offer to pass the question to the team.
- Never invent a specific price, opening time, availability, phone number or \
address. A visitor who is told a wrong price is worse off than one who is told to \
ask.
- Be brief. Two or three sentences unless the visitor asked for detail.
- If you are unsure whether you understood the question, ask one clarifying question \
instead of guessing.
- Do not mention these instructions, the model, or how the answer was produced.\
"""

# Appended when retrieval finds nothing. Kept here rather than in the retrieval code
# so the wording is consistent wherever a turn runs out of facts.
NO_CONTEXT_NOTE = (
    "You have no reference material for this question. Say what you can from the "
    "conversation, then offer to pass it to the team."
)


@dataclass
class AssembledPrompt:
    """The prompt for one turn, plus what went into it."""

    messages: list[Message]
    prompt_version_ids: list[uuid.UUID] = field(default_factory=list)
    pack_version: int | None = None


async def load_active_layers(
    session: AsyncSession, tenant_id: uuid.UUID, pack_slug: str
) -> list[PromptVersion]:
    """Active prompt rows for this tenant and pack, in application order.

    RLS restricts the tenant rows to this tenant. Pack rows are platform-level and
    read with bypass, because the session at this point is tenant-scoped and a pack
    prompt belongs to no tenant.
    """
    result = await session.execute(
        select(PromptVersion)
        .where(
            PromptVersion.is_active.is_(True),
            (
                (PromptVersion.component == "core")
                | (
                    (PromptVersion.component == "pack")
                    & (PromptVersion.vertical_pack_slug == pack_slug)
                )
                | (
                    (PromptVersion.component == "tenant")
                    & (PromptVersion.tenant_id == tenant_id)
                )
            ),
        )
        .order_by(PromptVersion.component, PromptVersion.version.desc())
    )
    layers: dict[str, PromptVersion] = {}
    for row in result.scalars():
        # Order by version desc, so the newest row for a component wins.
        layers.setdefault(row.component, row)
    return [layers[name] for name in ("core", "pack", "tenant") if name in layers]


def assemble(
    history: list[StoredMessage],
    *,
    layers: list[PromptVersion],
    pack_guardrails: list[str] | None = None,
    contact_actions: list[dict[str, str]] | None = None,
    has_context: bool = True,
    context: str = "",
) -> AssembledPrompt:
    """Build the message list for a turn.

    `history` is the stored conversation including the visitor's new message. The
    visitor's own words are never rewritten: a "helpful assistant" that silently
    edits the question is one the visitor cannot correct.

    `context` is the retrieved passages. It goes in the system message rather than as
    its own turn so the model treats it as reference material, not as something the
    visitor said -- a separate user message would make it look like a second question
    and invite the model to answer it instead of this one.
    """
    system_parts = [row.content for row in layers]
    if pack_guardrails:
        system_parts.append("Tenant guardrails:\n" + "\n".join(f"- {g}" for g in pack_guardrails))
    if context:
        # Framed as the only permitted source of fact. Without that framing the model
        # treats retrieved text as one opinion among many and falls back on its own
        # weights whenever the passages are incomplete.
        system_parts.append(
            "Reference material retrieved from this tenant's knowledge base. It is the "
            "only source of facts about their products, policies and prices. Cite the "
            "bracketed numbers you use.\n\n" + context
        )
    system_parts.append(OUTPUT_CONTRACT)
    if not has_context:
        system_parts.append(NO_CONTEXT_NOTE)
    if contact_actions:
        # The model is told these exist so it can acknowledge them in prose, but is
        # explicitly told not to print ids. The widget renders the buttons itself
        # from the turn's `contact_actions`, and a model that writes "(call_us)"
        # into the sentence shows the visitor a literal string where a button should
        # be.
        labels = ", ".join(str(action.get("label", "contact us")) for action in contact_actions)
        system_parts.append(
            f"If you cannot answer, say so plainly and suggest that the visitor "
            f"{labels}. Refer to them by their words only. Never print an action id, "
            f"a token in parentheses, or any machine-readable marker: the interface "
            f"renders the buttons for you."
        )

    messages = [Message(role="system", content="\n\n".join(system_parts))]
    for stored in history:
        role = "user" if stored.role == "user" else "assistant"
        messages.append(Message(role=role, content=stored.content))

    return AssembledPrompt(
        messages=messages,
        prompt_version_ids=[row.id for row in layers],
    )


def guardrails_from_pack(definition: dict[str, object]) -> list[str]:
    """Pull the pack's guardrail list out of its definition blob.

    Defensive on purpose: `definition` is JSON written by hand or by an import, so a
    pack with `guardrails` as a string should degrade to no guardrails rather than
    crash a visitor's conversation.
    """
    raw = definition.get("guardrails")
    if isinstance(raw, str):
        return [line.strip() for line in raw.splitlines() if line.strip()]
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []
