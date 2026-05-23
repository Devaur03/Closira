"""
Stage 2 — Lead Qualification.

Once the customer's questions are handled, the assistant asks a short, fixed
set of structured questions to qualify the lead. Using the SAME questions
every session keeps the collected data consistent and comparable across
leads — important for a real SMB pipeline.

The stage is a tiny state machine driven by the orchestrator:
    next_question() -> record_answer() -> ... -> summarise()
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .. import llm_client
from ..prompts import QUALIFICATION_QUESTIONS, qualification_summary_prompt


@dataclass
class QualificationStage:
    """Tracks progress through the structured qualification questions."""

    _index: int = 0
    # Stored as (question, answer) pairs in the order they were asked.
    answers: list[tuple[str, str]] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return self._index >= len(QUALIFICATION_QUESTIONS)

    def next_question(self) -> str | None:
        """Return the next qualification question, or None if finished."""
        if self.is_complete:
            return None
        return QUALIFICATION_QUESTIONS[self._index]

    def record_answer(self, answer: str) -> None:
        """Store the customer's answer to the current question."""
        if self.is_complete:
            return
        question = QUALIFICATION_QUESTIONS[self._index]
        self.answers.append((question, answer.strip()))
        self._index += 1

    def summarise(self) -> dict:
        """Turn the collected answers into a structured lead summary.

        Returns a dict with treatment_interest, prior_experience, timeframe,
        lead_quality and notes. Falls back to a safe 'unknown' summary if the
        model call fails — qualification data is useful but not safety
        critical, so a failure here must not abort the session.
        """
        if not self.answers:
            return {
                "treatment_interest": "unspecified",
                "prior_experience": "unknown",
                "timeframe": "unknown",
                "lead_quality": "cold",
                "notes": "No qualification answers were collected.",
            }

        qa_block = "\n".join(
            f"Q{i + 1}: {q}\nA{i + 1}: {a}"
            for i, (q, a) in enumerate(self.answers)
        )

        try:
            data = llm_client.complete_json(
                qualification_summary_prompt(),
                [{"role": "user", "content": qa_block}],
            )
        except llm_client.LLMError:
            return {
                "treatment_interest": "unspecified",
                "prior_experience": "unknown",
                "timeframe": "unknown",
                "lead_quality": "warm",
                "notes": "Qualification answers collected but summary "
                "generation failed; see raw transcript.",
            }

        # Normalise expected keys so downstream code is safe.
        return {
            "treatment_interest": data.get("treatment_interest", "unspecified"),
            "prior_experience": data.get("prior_experience", "unknown"),
            "timeframe": data.get("timeframe", "unknown"),
            "lead_quality": data.get("lead_quality", "warm"),
            "notes": data.get("notes", ""),
        }
