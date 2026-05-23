"""
Conversation orchestrator.

This module wires the four stages into a single end-to-end flow and owns all
session state. It is the "clear flow from intake to summary" the assignment
asks for:

    GREETING
       |
       v
    [ FAQ ]  <-- Stage 1, answers from the SOP only
       |        (Stage 3 escalation check runs on EVERY customer message)
       v
    [ QUALIFICATION ]  <-- Stage 2, structured lead questions
       |
       v
    [ SUMMARY ]  <-- Stage 4, structured end-of-session summary
       |
       v
     ENDED

Escalation (Stage 3) can interrupt at any point and route straight to the
summary. The orchestrator — not the model — owns phase transitions, so the
flow is deterministic and easy to follow.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from . import config, llm_client
from .sop import business_name, escalation_handoff_message
from .stages import escalation, faq, summary
from .stages.qualification import QualificationStage

# Classifier escalation reasons that end the session immediately and route to
# a human (a person must take over). Out-of-scope SOP gaps are handled more
# softly — see _handle_faq below.
HARD_HANDOFF_REASONS = {
    "complaint",
    "medical_question",
    "pricing_negotiation",
    "angry_sentiment",
    "explicit_request",
}


@dataclass
class TurnResult:
    """What the orchestrator produces for one customer turn."""

    messages: list[str] = field(default_factory=list)
    ended: bool = False


class Conversation:
    """Owns the state and flow of a single customer support session."""

    def __init__(self) -> None:
        self.session_id: str = uuid.uuid4().hex[:12]
        self.history: list[dict[str, str]] = []
        self.phase: str = "faq"  # faq | qualification | ended
        self.qualification = QualificationStage()

        # Escalation / grounding bookkeeping.
        self.escalated: bool = False
        self.escalation_reason: str = "none"
        self.sop_gap_questions: list[str] = []

        # True once the assistant has asked "is there anything else?" and is
        # waiting to find out whether the customer has more questions.
        self._awaiting_followup: bool = False
        self._answered_something: bool = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def greeting(self) -> str:
        return (
            f"Hi, thanks for messaging {business_name()}! I'm Bloom "
            "Assistant, the clinic's virtual assistant. How can I help you "
            "today?"
        )

    def process(self, customer_message: str) -> TurnResult:
        """Process one customer message and return the assistant's reply."""
        if self.phase == "ended":
            return TurnResult(messages=["This session has ended."], ended=True)

        history_before = list(self.history)
        self.history.append({"role": "user", "content": customer_message})

        # --- Stage 3: escalation check runs on EVERY message first --------
        decision = escalation.detect(
            history_before, customer_message, self.session_id
        )
        if decision.escalate and decision.reason in HARD_HANDOFF_REASONS:
            return self._handle_hard_escalation(
                decision.reason, customer_message
            )

        # --- Route by phase ----------------------------------------------
        if self.phase == "faq":
            return self._handle_faq(history_before, customer_message)
        if self.phase == "qualification":
            return self._handle_qualification(customer_message)

        return TurnResult(messages=["This session has ended."], ended=True)

    def build_summary(self) -> dict:
        """Run Stage 4 — the structured end-of-session summary."""
        qual = (
            self.qualification.summarise()
            if self.qualification.answers
            else None
        )
        return summary.generate(
            self.history,
            qualification=qual,
            escalated=self.escalated,
            escalation_reason=self.escalation_reason,
            sop_gap_questions=self.sop_gap_questions,
        )

    # ------------------------------------------------------------------
    # Phase handlers
    # ------------------------------------------------------------------
    def _handle_faq(
        self, history_before: list[dict[str, str]], customer_message: str
    ) -> TurnResult:
        """Stage 1 — answer from the SOP, then steer toward qualification."""
        # If we previously asked "anything else?", first find out whether the
        # customer still has questions or is ready to move on.
        if self._awaiting_followup:
            self._awaiting_followup = False
            if self._customer_is_done(customer_message):
                return self._begin_qualification()
            # Otherwise it's a new question — fall through and answer it.

        result = faq.answer(history_before, customer_message)
        self.history.append({"role": "assistant", "content": result.reply})
        messages = [result.reply]

        if result.is_sop_gap:
            self.sop_gap_questions.append(customer_message)

        # Decide escalation severity for a FAQ-stage signal.
        if result.escalate:
            severity = self._faq_escalation_severity(result)
            if severity == "hard":
                self.escalated = True
                self.escalation_reason = (
                    result.escalation_reason
                    if result.escalation_reason != "none"
                    else "low_confidence"
                )
                escalation.log_external_escalation(
                    self.session_id,
                    self.escalation_reason,
                    f"FAQ stage handed off (confidence={result.confidence:.2f}).",
                    customer_message,
                    confidence=result.confidence,
                    source="faq_stage",
                )
                self.phase = "ended"
                return TurnResult(messages=messages, ended=True)

            # Soft escalation: an out-of-scope SOP gap. The AI has already
            # acknowledged it honestly; flag + log it but keep helping.
            self.escalated = True
            self.escalation_reason = "out_of_scope"
            escalation.log_external_escalation(
                self.session_id,
                "out_of_scope",
                "Question not covered by the SOP; flagged for the clinic team.",
                customer_message,
                confidence=result.confidence,
                source="faq_stage",
            )

        # SOP rule: more than N unanswered questions -> hard handoff.
        if len(self.sop_gap_questions) > config.MAX_UNANSWERED_QUESTIONS:
            self.escalated = True
            self.escalation_reason = "unanswered_questions"
            handoff = escalation_handoff_message("unanswered_questions")
            self.history.append({"role": "assistant", "content": handoff})
            escalation.log_external_escalation(
                self.session_id,
                "unanswered_questions",
                f"{len(self.sop_gap_questions)} questions could not be "
                "answered from the SOP.",
                customer_message,
                source="unanswered_counter",
            )
            messages.append(handoff)
            self.phase = "ended"
            return TurnResult(messages=messages, ended=True)

        if result.answered_from_sop:
            self._answered_something = True

        # Invite the next question or, once we've helped, move to qualifying.
        if self._answered_something:
            nudge = (
                "Is there anything else I can help with? If not, I'd love to "
                "ask a couple of quick questions so we can point you in the "
                "right direction."
            )
        else:
            nudge = "Is there anything else I can help you with?"
        self.history.append({"role": "assistant", "content": nudge})
        messages.append(nudge)
        self._awaiting_followup = True
        return TurnResult(messages=messages)

    def _begin_qualification(self) -> TurnResult:
        """Transition from FAQ into Stage 2 and ask the first question."""
        self.phase = "qualification"
        question = self.qualification.next_question()
        lead_in = "Great — just a couple of quick questions, then."
        msg = f"{lead_in} {question}"
        self.history.append({"role": "assistant", "content": msg})
        return TurnResult(messages=[msg])

    def _handle_qualification(self, customer_message: str) -> TurnResult:
        """Stage 2 — record the answer and ask the next question, or finish."""
        self.qualification.record_answer(customer_message)
        next_question = self.qualification.next_question()

        if next_question is not None:
            self.history.append(
                {"role": "assistant", "content": next_question}
            )
            return TurnResult(messages=[next_question])

        # Qualification complete — close the session; summary follows.
        closing = (
            "Thank you — that's really helpful. I've noted everything down "
            "and a member of our team will follow up to help you book. Have "
            "a lovely day!"
        )
        self.history.append({"role": "assistant", "content": closing})
        self.phase = "ended"
        return TurnResult(messages=[closing], ended=True)

    def _handle_hard_escalation(
        self, reason: str, customer_message: str
    ) -> TurnResult:
        """Route a classifier-detected escalation straight to a human."""
        self.escalated = True
        self.escalation_reason = reason
        handoff = escalation_handoff_message(reason)
        self.history.append({"role": "assistant", "content": handoff})
        self.phase = "ended"
        return TurnResult(messages=[handoff], ended=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _faq_escalation_severity(result: faq.FAQResult) -> str:
        """Classify a FAQ-stage escalation as 'hard' or 'soft'."""
        if result.escalation_reason in HARD_HANDOFF_REASONS:
            return "hard"
        if result.is_sop_gap:
            return "soft"  # out-of-scope: acknowledged, flagged, keep helping
        # Answered from SOP but genuinely uncertain -> hand off.
        return "hard"

    @staticmethod
    def _customer_is_done(message: str) -> bool:
        """Decide whether the customer has no further questions.

        A short heuristic catches the obvious cases instantly; anything
        ambiguous is passed to the model for a yes/no intent classification.
        """
        text = message.strip().lower()
        done_phrases = {
            "no", "no thanks", "no thank you", "nope", "that's all",
            "thats all", "that's it", "thats it", "nothing else", "i'm good",
            "im good", "all good", "we're done", "were done", "done", "nah",
        }
        if text in done_phrases:
            return True
        question_markers = ("?", "how", "what", "when", "where", "can ", "do ")
        if any(m in text for m in question_markers):
            return False

        # Ambiguous — ask the model.
        try:
            data = llm_client.complete_json(
                "You classify a customer's reply to the question 'Is there "
                "anything else I can help with?'. Reply with JSON only: "
                '{"intent": "more" | "done"}. "more" means they have another '
                'question or request; "done" means they have nothing else.',
                [{"role": "user", "content": message}],
                temperature=0.0,
            )
            return str(data.get("intent", "more")).lower() == "done"
        except llm_client.LLMError:
            return False  # when unsure, keep helping rather than cut short
