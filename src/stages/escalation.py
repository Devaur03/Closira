"""
Stage 3 — Escalation Detection.

This stage decides when the AI must stop answering and hand the customer to
a human. It is deliberately implemented as a standalone classifier call that
runs on EVERY inbound customer message, before the FAQ stage. Keeping it
separate (rather than relying only on the answer-generation model to
self-report) makes escalation:

  * reliable  - a single-purpose prompt is harder to distract;
  * auditable - every decision is logged with a reason;
  * testable  - it can be exercised independently of answer quality.

Escalation can be raised by three independent paths, and the orchestrator
trusts whichever fires first:

  1. The classifier here (sentiment / scope / explicit request).
  2. The FAQ stage self-reporting low confidence or an in-answer trigger.
  3. A deterministic counter: more than N unanswered questions (SOP rule).
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import llm_client, logger
from ..prompts import escalation_classifier_prompt


@dataclass
class EscalationDecision:
    """The outcome of an escalation check."""

    escalate: bool
    reason: str = "none"
    sentiment: str = "neutral"
    confidence: float = 1.0
    rationale: str = ""
    source: str = "classifier"  # classifier | faq_stage | unanswered_counter


def _format_history(history: list[dict[str, str]], limit: int = 6) -> str:
    """Render recent turns as context for the classifier."""
    recent = history[-limit:]
    lines = []
    for turn in recent:
        speaker = "Customer" if turn["role"] == "user" else "Assistant"
        lines.append(f"{speaker}: {turn['content']}")
    return "\n".join(lines) if lines else "(no prior turns)"


def detect(
    history: list[dict[str, str]],
    customer_message: str,
    session_id: str,
) -> EscalationDecision:
    """Run the escalation classifier on the latest customer message.

    On a positive decision the escalation is logged immediately so there is
    an audit trail even if the conversation ends abruptly.
    """
    context = _format_history(history)
    user_block = (
        f"CONVERSATION SO FAR:\n{context}\n\n"
        f"CUSTOMER'S LATEST MESSAGE:\n{customer_message}"
    )

    try:
        data = llm_client.complete_json(
            escalation_classifier_prompt(),
            [{"role": "user", "content": user_block}],
            temperature=0.0,  # deterministic safety decision
        )
    except llm_client.LLMError:
        # Fail safe: if the classifier itself fails, do NOT silently drop the
        # safety check — escalate so a human reviews the conversation.
        decision = EscalationDecision(
            escalate=True,
            reason="low_confidence",
            confidence=0.0,
            rationale="Escalation classifier failed; escalating as a safe default.",
            source="classifier",
        )
        logger.log_escalation(
            session_id,
            decision.reason,
            decision.rationale,
            customer_message,
            confidence=0.0,
            source="classifier_error",
        )
        return decision

    decision = EscalationDecision(
        escalate=bool(data.get("escalate", False)),
        reason=str(data.get("reason", "none")),
        sentiment=str(data.get("sentiment", "neutral")),
        confidence=float(data.get("confidence", 1.0)),
        rationale=str(data.get("rationale", "")),
        source="classifier",
    )

    if decision.escalate:
        logger.log_escalation(
            session_id,
            decision.reason,
            decision.rationale,
            customer_message,
            confidence=decision.confidence,
            source="classifier",
        )

    return decision


def log_external_escalation(
    session_id: str,
    reason: str,
    rationale: str,
    customer_message: str,
    *,
    confidence: float | None = None,
    source: str = "faq_stage",
) -> None:
    """Record an escalation raised outside the classifier (FAQ stage or the
    deterministic unanswered-question counter)."""
    logger.log_escalation(
        session_id,
        reason,
        rationale,
        customer_message,
        confidence=confidence,
        source=source,
    )
