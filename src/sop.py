"""
SOP (Standard Operating Procedure) loading and formatting.

The SOP is the single source of truth the AI is allowed to answer from.
This module loads it and renders it as a clean, readable block of text that
is embedded verbatim into the system prompt — the model never sees anything
beyond what is rendered here.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from . import config


@lru_cache(maxsize=1)
def load_sop() -> dict[str, Any]:
    """Load and cache the SOP JSON file."""
    try:
        with open(config.SOP_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"SOP file not found at {config.SOP_PATH}. "
            "The workflow cannot run without its knowledge source."
        ) from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"SOP file is not valid JSON: {exc}") from exc


def business_name() -> str:
    return load_sop().get("business", {}).get("name", "the business")


def render_sop_text() -> str:
    """Render the SOP as a structured plain-text block for the system prompt.

    A human-readable rendering (rather than raw JSON) keeps the model focused
    on the facts and avoids it copying JSON syntax into customer replies.
    """
    sop = load_sop()
    biz = sop.get("business", {})
    lines: list[str] = []

    lines.append(f"BUSINESS: {biz.get('name', '')}")
    lines.append(f"Type: {biz.get('type', '')}")
    lines.append(f"Location: {biz.get('location', '')}")
    lines.append(f"Phone: {biz.get('phone', '')}")
    if biz.get("whatsapp"):
        lines.append(f"WhatsApp: {biz['whatsapp']}")
    if biz.get("website"):
        lines.append(f"Website: {biz['website']}")

    hours = biz.get("hours", {})
    if hours:
        lines.append("\nOPENING HOURS:")
        for day, value in hours.items():
            lines.append(f"  - {day}: {value}")

    services = sop.get("services", [])
    if services:
        lines.append("\nSERVICES & PRICING:")
        for svc in services:
            line = f"  - {svc.get('name', '')}: from {svc.get('price_from', '')}"
            if svc.get("duration"):
                line += f", approx. {svc['duration']}"
            lines.append(line)
            if svc.get("notes"):
                lines.append(f"      Note: {svc['notes']}")

    booking = sop.get("booking", {})
    if booking:
        lines.append("\nBOOKING:")
        if booking.get("channels"):
            lines.append(f"  - Channels: {', '.join(booking['channels'])}")
        for key in ("deposit", "cancellation", "late_arrival"):
            if booking.get(key):
                lines.append(f"  - {booking[key]}")

    policies = sop.get("policies", {})
    if policies:
        lines.append("\nPOLICIES:")
        for key, value in policies.items():
            lines.append(f"  - {key.replace('_', ' ').title()}: {value}")

    faqs = sop.get("faqs", [])
    if faqs:
        lines.append("\nFREQUENTLY ASKED QUESTIONS:")
        for faq in faqs:
            lines.append(f"  Q: {faq.get('question', '')}")
            lines.append(f"  A: {faq.get('answer', '')}")

    rules = sop.get("escalation_rules", [])
    if rules:
        lines.append("\nESCALATION RULES (hand off to a human if any apply):")
        for rule in rules:
            lines.append(f"  - [{rule.get('id', '')}] {rule.get('trigger', '')}")

    return "\n".join(lines)


def escalation_handoff_message(reason_id: str) -> str:
    """Return the customer-facing handoff message for a given escalation id."""
    for rule in load_sop().get("escalation_rules", []):
        if rule.get("id") == reason_id:
            return rule.get("handoff_message", "")
    return (
        "I'm connecting you with a member of our clinic team who can help "
        "you further."
    )
