"""
Stage 4 — Conversation Summary.

At the end of a session this stage produces a structured summary the clinic
team can act on: customer intent, key details collected, SOP gaps
identified, escalation status, and a recommended next action.

The summary is generated from the full transcript plus any qualification
data gathered in Stage 2, and is rendered both as a dict (for logging) and
as readable text (for the CLI and transcripts).
"""

from __future__ import annotations

import json

from .. import llm_client
from ..prompts import summary_system_prompt


def generate(
    history: list[dict[str, str]],
    *,
    qualification: dict | None = None,
    escalated: bool = False,
    escalation_reason: str = "none",
    sop_gap_questions: list[str] | None = None,
) -> dict:
    """Build the structured end-of-session summary.

    Deterministic facts the orchestrator already knows (escalation status,
    the list of unanswered questions) are passed in and used to anchor /
    correct the model's output, so the summary cannot contradict what
    actually happened.
    """
    sop_gap_questions = sop_gap_questions or []

    transcript = "\n".join(
        f"{'Customer' if t['role'] == 'user' else 'Assistant'}: {t['content']}"
        for t in history
    )

    context_parts = [f"TRANSCRIPT:\n{transcript}"]
    if qualification:
        context_parts.append(
            "QUALIFICATION DATA COLLECTED:\n" + json.dumps(qualification, indent=2)
        )
    context_parts.append(
        "FACTS KNOWN BY THE WORKFLOW (treat as authoritative):\n"
        f"- escalated: {escalated}\n"
        f"- escalation_reason: {escalation_reason}\n"
        f"- questions the SOP could not answer: "
        f"{sop_gap_questions if sop_gap_questions else 'none'}"
    )
    user_block = "\n\n".join(context_parts)

    try:
        data = llm_client.complete_json(
            summary_system_prompt(),
            [{"role": "user", "content": user_block}],
        )
    except llm_client.LLMError:
        data = {}

    # Anchor the model output to facts the workflow is certain about.
    summary = {
        "customer_intent": data.get("customer_intent", "Not determined."),
        "key_details": data.get("key_details", []),
        "sop_gaps": data.get("sop_gaps") or sop_gap_questions,
        "escalated": escalated,
        "escalation_reason": escalation_reason if escalated else "none",
        "recommended_next_action": data.get(
            "recommended_next_action", "Review the transcript and follow up."
        ),
    }
    return summary


def render(summary: dict) -> str:
    """Render a summary dict as a clean text block for the CLI / transcripts."""
    lines: list[str] = []
    lines.append("=" * 60)
    lines.append("CONVERSATION SUMMARY")
    lines.append("=" * 60)
    lines.append(f"Customer intent : {summary.get('customer_intent', '')}")

    lines.append("Key details     :")
    details = summary.get("key_details", [])
    if details:
        for item in details:
            lines.append(f"  - {item}")
    else:
        lines.append("  - (none recorded)")

    lines.append("SOP gaps        :")
    gaps = summary.get("sop_gaps", [])
    if gaps:
        for item in gaps:
            lines.append(f"  - {item}")
    else:
        lines.append("  - None identified")

    escalated = summary.get("escalated", False)
    lines.append(f"Escalated       : {'YES' if escalated else 'No'}")
    if escalated:
        lines.append(f"Escalation reason: {summary.get('escalation_reason', '')}")

    lines.append(f"Next action     : {summary.get('recommended_next_action', '')}")
    lines.append("=" * 60)
    return "\n".join(lines)
