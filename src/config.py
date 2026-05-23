"""
Central configuration for the Closira customer-support workflow.

All tunable values live here so behaviour can be changed without touching
the workflow logic. Values are read from environment variables (optionally
loaded from a local .env file) with sensible defaults.
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# .env loading (optional dependency — the workflow still runs without it)
# --------------------------------------------------------------------------
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - dotenv is optional
    pass


# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOP_PATH = PROJECT_ROOT / "data" / "sop.json"
LOG_DIR = PROJECT_ROOT / "logs"
ESCALATION_LOG = LOG_DIR / "escalations.log"


# --------------------------------------------------------------------------
# LLM provider selection
# --------------------------------------------------------------------------
# LLM_PROVIDER may be "anthropic", "openai", or "ollama". If left unset the
# workflow auto-detects: a hosted API key takes priority, otherwise it falls
# back to a local Ollama model so the project runs with zero configuration.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "").strip().lower()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

# Default models — overridable via env vars.
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Ollama fallback — a local, free model used when no hosted API key is set.
# Ollama exposes an OpenAI-compatible API, so no extra dependency is needed.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")


def resolve_provider() -> str:
    """Decide which LLM provider to use.

    Priority:
      1. An explicit LLM_PROVIDER env var ("anthropic" | "openai" | "ollama").
      2. A hosted API key, if present (Anthropic preferred, then OpenAI).
      3. Otherwise, fall back to a local Ollama model.

    This means a recruiter only has to drop an API key into .env and the
    workflow uses it automatically; with no key it still runs locally on
    Ollama. It never raises — there is always a usable default.
    """
    if LLM_PROVIDER in ("anthropic", "openai", "ollama"):
        return LLM_PROVIDER
    if ANTHROPIC_API_KEY:
        return "anthropic"
    if OPENAI_API_KEY:
        return "openai"
    return "ollama"


# --------------------------------------------------------------------------
# Workflow behaviour tuning
# --------------------------------------------------------------------------
# Confidence below this threshold triggers an escalation to a human agent.
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.6"))

# Number of customer questions that cannot be answered from the SOP before
# the conversation is escalated (matches the SOP "> 2 unanswered" rule).
MAX_UNANSWERED_QUESTIONS = int(os.getenv("MAX_UNANSWERED_QUESTIONS", "2"))

# How many qualification questions to ask the lead.
QUALIFICATION_QUESTION_COUNT = int(os.getenv("QUALIFICATION_QUESTION_COUNT", "3"))

# LLM sampling temperature — kept low for grounded, consistent answers.
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))

# Max tokens per LLM response.
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1024"))
