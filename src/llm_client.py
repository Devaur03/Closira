"""
Provider-agnostic LLM client.

The workflow only ever talks to this module, never directly to a vendor SDK.
That keeps the four workflow stages identical regardless of whether the
underlying model is Anthropic Claude or OpenAI.

Two entry points are exposed:

* ``complete``      -> returns a plain-text completion.
* ``complete_json`` -> returns a parsed dict, used everywhere the workflow
                       needs structured output (confidence flags, escalation
                       decisions, summaries).

``complete_json`` is the backbone of the reliability design: every stage
asks the model for JSON so the Python layer can inspect confidence and
escalation flags deterministically instead of parsing free text.
"""

from __future__ import annotations

import json
import re
from typing import Any

from . import config


class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns unusable output."""


# --------------------------------------------------------------------------
# Lazy SDK clients (only the selected provider's SDK needs to be installed)
# --------------------------------------------------------------------------
_anthropic_client = None
_openai_client = None
_ollama_client = None


def _get_anthropic():
    global _anthropic_client
    if _anthropic_client is None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover
            raise LLMError(
                "The 'anthropic' package is not installed. Run: pip install anthropic"
            ) from exc
        if not config.ANTHROPIC_API_KEY:
            raise LLMError("ANTHROPIC_API_KEY is not set.")
        _anthropic_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _anthropic_client


def _get_openai():
    global _openai_client
    if _openai_client is None:
        try:
            import openai
        except ImportError as exc:  # pragma: no cover
            raise LLMError(
                "The 'openai' package is not installed. Run: pip install openai"
            ) from exc
        if not config.OPENAI_API_KEY:
            raise LLMError("OPENAI_API_KEY is not set.")
        _openai_client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
    return _openai_client


def _get_ollama():
    """Return an OpenAI-SDK client pointed at the local Ollama server.

    Ollama serves an OpenAI-compatible API, so no separate SDK is needed —
    the 'openai' package is reused with a local base URL and a placeholder
    key (Ollama does not authenticate).
    """
    global _ollama_client
    if _ollama_client is None:
        try:
            import openai
        except ImportError as exc:  # pragma: no cover
            raise LLMError(
                "The 'openai' package is required for the Ollama fallback. "
                "Run: pip install openai"
            ) from exc
        _ollama_client = openai.OpenAI(
            base_url=config.OLLAMA_BASE_URL,
            api_key="ollama",  # placeholder — Ollama ignores it
        )
    return _ollama_client


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def complete(
    system_prompt: str,
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
    json_mode: bool = False,
) -> str:
    """Return a plain-text completion from the configured provider.

    ``messages`` is a list of {"role": "user"|"assistant", "content": str}.
    The system prompt is passed separately, matching every vendor's API.

    When ``json_mode`` is True, providers that support native JSON output
    (OpenAI and Ollama) are asked to return a JSON object. This noticeably
    improves reliability on small local models such as qwen2.5:1.5b.
    """
    provider = config.resolve_provider()
    temperature = config.TEMPERATURE if temperature is None else temperature
    max_tokens = config.MAX_TOKENS if max_tokens is None else max_tokens

    try:
        if provider == "anthropic":
            client = _get_anthropic()
            resp = client.messages.create(
                model=config.ANTHROPIC_MODEL,
                system=system_prompt,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return resp.content[0].text.strip()

        # OpenAI and Ollama share the same OpenAI-compatible chat API.
        if provider == "ollama":
            client, model = _get_ollama(), config.OLLAMA_MODEL
        else:  # provider == "openai"
            client, model = _get_openai(), config.OPENAI_MODEL

        kwargs: dict = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                *messages,
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(**kwargs)
        return (resp.choices[0].message.content or "").strip()
    except LLMError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface any SDK/network error uniformly
        hint = ""
        if provider == "ollama":
            hint = (
                " | Is Ollama running? Start it with 'ollama serve' and pull "
                f"the model with 'ollama pull {config.OLLAMA_MODEL}'."
            )
        raise LLMError(f"LLM request failed ({provider}): {exc}{hint}") from exc


def complete_json(
    system_prompt: str,
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """Return a parsed JSON object from the model.

    The system prompt must already instruct the model to reply with JSON
    only. This function defends against the common failure mode of the model
    wrapping JSON in prose or markdown fences by extracting the first
    balanced ``{...}`` block before parsing.
    """
    raw = complete(
        system_prompt,
        messages,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=True,
    )
    return _parse_json(raw)


def _parse_json(raw: str) -> dict[str, Any]:
    """Best-effort extraction of a JSON object from a model response."""
    text = raw.strip()

    # Strip ```json ... ``` fences if present.
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fall back to the first balanced brace block.
    start = text.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start : i + 1])
                    except json.JSONDecodeError:
                        break

    raise LLMError(f"Model did not return valid JSON. Raw output:\n{raw}")
