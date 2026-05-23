"""
Stage 1 — FAQ Answering.

Answers an inbound customer question using ONLY the SOP. The model is asked
to return JSON so the Python layer can read its self-reported confidence and
grounding flag and act on them deterministically, instead of trusting free
text.

This stage never decides escalation on its own authority alone — it reports
signals (low confidence, in-answer triggers, out-of-scope) that the
orchestrator combines with the dedicated escalation classifier.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import config, llm_client
from ..prompts import faq_system_prompt


@dataclass
class FAQResult:
    """The outcome of answering one customer message."""

    reply: str
    answered_from_sop: bool
    confidence: float
    escalate: bool
    escalation_reason: str
    # True when the question could not be answered from the SOP — the
    # orchestrator uses this to increment the unanswered-question counter.
    is_sop_gap: bool


def answer(history: list[dict[str, str]], customer_message: str) -> FAQResult:
    """Generate a grounded answer to the customer's message.

    ``history`` is the running list of {"role", "content"} turns. The current
    customer message is appended before sending so the model has full
    conversational context.
    """
    messages = [*history, {"role": "user", "content": customer_message}]

    try:
        data = llm_client.complete_json(faq_system_prompt(), messages)
    except llm_client.LLMError:
        # Fail gracefully: never fabricate an answer. Hand off instead.
        return FAQResult(
            reply=(
                "Sorry, I'm having a technical issue on my end. Let me pass "
                "you to a member of our team who can help right away."
            ),
            answered_from_sop=False,
            confidence=0.0,
            escalate=True,
            escalation_reason="low_confidence",
            is_sop_gap=False,
        )

    reply = str(data.get("reply", "")).strip()
    answered_from_sop = bool(data.get("answered_from_sop", False))
    confidence = float(data.get("confidence", 0.0))
    escalate = bool(data.get("escalate", False))
    reason = str(data.get("escalation_reason", "none"))

    # Confidence-threshold gate: even if the model did not set escalate=true,
    # a confidence below the configured threshold forces an escalation. This
    # is the core of the "fail gracefully" requirement.
    if confidence < config.CONFIDENCE_THRESHOLD:
        escalate = True
        if reason == "none":
            reason = "low_confidence"

    # An out-of-scope answer is both an escalation signal and a SOP gap.
    is_sop_gap = not answered_from_sop

    return FAQResult(
        reply=reply,
        answered_from_sop=answered_from_sop,
        confidence=confidence,
        escalate=escalate,
        escalation_reason=reason,
        is_sop_gap=is_sop_gap,
    )
