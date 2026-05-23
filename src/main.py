"""
CLI entry point for the Closira customer-support workflow.

Usage
-----
Interactive mode (you play the customer):
    python -m src.main

Scripted mode (replays customer lines from a file — used to reproduce the
test transcripts):
    python -m src.main --script test_transcripts/scripts/01_in_sop.txt

In both modes the session runs end-to-end through all four stages and prints
a structured conversation summary when it finishes. A full transcript is
saved to logs/transcripts/.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from . import config
from .conversation import Conversation
from .stages import summary as summary_stage

BANNER = """
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  Stages : FAQ -> Qualification -> Escalation -> Summary
  Type 'exit' or 'quit' at any time to end the session.
------------------------------------------------------------
"""


def _print_assistant(messages: list[str]) -> None:
    for msg in messages:
        print(f"\nAssistant: {msg}")


def _save_transcript(convo: Conversation, summary_text: str) -> Path:
    """Write the full transcript + summary to logs/transcripts/."""
    out_dir = config.LOG_DIR / "transcripts"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out_dir / f"session_{stamp}_{convo.session_id}.md"

    lines = [f"# Session {convo.session_id}", ""]
    for turn in convo.history:
        speaker = "Customer" if turn["role"] == "user" else "Assistant"
        lines.append(f"**{speaker}:** {turn['content']}")
        lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("```")
    lines.append(summary_text)
    lines.append("```")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _customer_inputs(script_path: str | None):
    """Yield customer messages from a script file, or from stdin live."""
    if script_path:
        text = Path(script_path).read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            print(f"\nCustomer: {line}")
            yield line
    else:
        while True:
            try:
                line = input("\nCustomer: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if line:
                yield line


def run(script_path: str | None = None) -> None:
    """Run one full customer-support session."""
    print(BANNER)

    # Show which provider is in use. With a hosted API key set, that key is
    # used; otherwise the workflow falls back to a local Ollama model.
    provider = config.resolve_provider()
    print(f"  LLM provider: {provider}")
    if provider == "ollama":
        print(
            f"  (local fallback — model: {config.OLLAMA_MODEL}. "
            "Set an API key in .env to use a hosted model.)"
        )
    print()

    convo = Conversation()
    print(f"Assistant: {convo.greeting()}")

    ended = False
    for message in _customer_inputs(script_path):
        if message.lower() in ("exit", "quit"):
            break
        result = convo.process(message)
        _print_assistant(result.messages)
        if result.ended:
            ended = True
            break

    if not ended:
        print("\n[Session ended by customer.]")

    # --- Stage 4: conversation summary -----------------------------------
    print("\nGenerating conversation summary...\n")
    summary_data = convo.build_summary()
    summary_text = summary_stage.render(summary_data)
    print(summary_text)

    transcript_path = _save_transcript(convo, summary_text)
    print(f"\nFull transcript saved to: {transcript_path}")
    if convo.escalated:
        print(f"Escalation logged to:     {config.ESCALATION_LOG}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Closira AI customer-support workflow (Bloom Aesthetics)."
    )
    parser.add_argument(
        "--script",
        metavar="FILE",
        help="Replay customer messages from a script file (one per line).",
    )
    args = parser.parse_args()
    run(script_path=args.script)


if __name__ == "__main__":
    main()
