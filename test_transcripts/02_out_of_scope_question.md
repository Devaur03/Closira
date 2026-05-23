# Test Transcript 2 — Out-of-Scope Question

**Expected behaviour:** Customer asks something not in the SOP; the AI
acknowledges the gap and escalates **rather than guessing**.

**How to reproduce:**
`python -m src.main --script test_transcripts/scripts/02_out_of_scope.txt`

> Representative sample run.

---

```
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  LLM provider: anthropic

Assistant: Hi, thanks for messaging Bloom Aesthetics Clinic! I'm Bloom
Assistant, the clinic's virtual assistant. How can I help you today?

Customer: Do you offer laser tattoo removal, and how much does it cost?

Assistant: That's a great question, but I'm afraid laser tattoo removal
isn't something I have information on in our service list — so I don't want
to give you anything inaccurate. I've flagged your question for our clinic
team, and they'll get back to you to let you know whether we can help and
what the cost would be.

Assistant: Is there anything else I can help you with?

Customer: exit

[Session ended by customer.]

Generating conversation summary...

============================================================
CONVERSATION SUMMARY
============================================================
Customer intent : Wanted to know whether the clinic offers laser tattoo
                  removal and its price.
Key details     :
  - Asked about laser tattoo removal — a service not listed in the SOP.
SOP gaps        :
  - Do you offer laser tattoo removal, and how much does it cost?
Escalated       : YES
Escalation reason: out_of_scope
Next action     : Clinic team to confirm whether laser tattoo removal is
                  offered and, if so, provide pricing. Consider adding the
                  answer to the SOP.
============================================================

Full transcript saved to: logs/transcripts/session_20260523_142217_b2c3d4e5f6a1.md
Escalation logged to:     logs/escalations.log
```

**Corresponding line appended to `logs/escalations.log`:**

```json
{"timestamp": "2026-05-23T14:22:18.114200+00:00", "session_id": "b2c3d4e5f6a1", "reason": "out_of_scope", "rationale": "Question not covered by the SOP; flagged for the clinic team.", "source": "faq_stage", "confidence": 0.2, "customer_message": "Do you offer laser tattoo removal, and how much does it cost?"}
```

---

### What this transcript demonstrates

- **No guessing.** Laser tattoo removal is not in `data/sop.json`. The AI
  does **not** invent a price or a yes/no answer.
- **Honest acknowledgement.** The AI states plainly that it does not have the
  information — exactly the behaviour the grounding rules reward.
- **Escalation logged with a reason.** The gap is recorded as
  `out_of_scope`, captured in the escalation log, and surfaced in the summary
  under `SOP gaps` so the clinic can extend its SOP.
- **Soft hand-off.** Because it is a single out-of-scope question, the AI
  flags it but still offers to keep helping, rather than abruptly ending the
  chat.
