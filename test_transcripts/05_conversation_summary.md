# Test Transcript 5 — Conversation Summary

**Expected behaviour:** At session end, the AI produces a clean, structured
summary with customer intent, key details, SOP gaps, and a next action.

**How to reproduce:**
`python -m src.main --script test_transcripts/scripts/05_conversation_summary.txt`

> Representative sample run. This is a full end-to-end session that exercises
> all four stages and ends with the Stage 4 summary.

---

```
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  LLM provider: anthropic

Assistant: Hi, thanks for messaging Bloom Aesthetics Clinic! I'm Bloom
Assistant, the clinic's virtual assistant. How can I help you today?

Customer: What services do you offer?

Assistant: We offer a range of treatments: Botox (anti-wrinkle injections)
from £200, dermal fillers from £250, chemical peels from £90, microneedling
from £150, and skin boosters from £180. We also offer a free 20-minute
consultation, which is a great place to start.

Assistant: Is there anything else I can help with? If not, I'd love to ask a
couple of quick questions so we can point you in the right direction.

Customer: Do I need to pay a deposit to book Botox?

Assistant: Yes — a £50 deposit is required for Botox and filler bookings.
The good news is it's not an extra charge: the deposit is deducted from your
final treatment price.

Assistant: Is there anything else I can help with? If not, I'd love to ask a
couple of quick questions so we can point you in the right direction.

Customer: No that's all thanks

Assistant: Great — just a couple of quick questions, then. To help us
recommend the right next step — which treatment are you most interested in?

Customer: Botox for my forehead lines

Assistant: Have you had this (or a similar) treatment before, or would this
be your first time?

Customer: I've had Botox once before, about a year ago

Assistant: And when are you hoping to come in? (For example: this week, this
month, or just exploring for now.)

Customer: Sometime this month if possible

Assistant: Thank you — that's really helpful. I've noted everything down and
a member of our team will follow up to help you book. Have a lovely day!

Generating conversation summary...

============================================================
CONVERSATION SUMMARY
============================================================
Customer intent : Wants to book Botox for forehead lines and asked about
                  the clinic's services and deposit policy.
Key details     :
  - Asked for the full service list (provided from SOP).
  - Asked about the Botox deposit (quoted: £50, deducted from final price).
  - Treatment interest: Botox for forehead lines.
  - Prior experience: returning — had Botox once, about a year ago.
  - Timeframe: soon — sometime this month.
  - Lead quality: hot.
SOP gaps        :
  - None identified
Escalated       : No
Next action     : Contact the customer to book a Botox appointment this
                  month for forehead lines and take the £50 deposit.
============================================================

Full transcript saved to: logs/transcripts/session_20260523_150115_e5f6a1b2c3d4.md
```

---

### What this transcript demonstrates

- **A clean end-to-end run** through all four stages: FAQ answering →
  qualification → (no escalation needed) → structured summary.
- **The Stage 4 summary is structured and actionable.** It separates
  *intent*, *key details*, *SOP gaps*, *escalation status*, and a single
  concrete *next action* — exactly what a clinic team member needs to pick
  up the lead.
- **The summary anchors to known facts.** `Escalated: No` and the empty
  `SOP gaps` list are taken from the workflow's own bookkeeping, not from the
  model's recollection, so the summary cannot contradict the session.
- **No hallucination across a longer conversation.** Every price and policy
  in the summary traces back to `data/sop.json`.
