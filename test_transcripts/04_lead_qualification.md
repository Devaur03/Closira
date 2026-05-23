# Test Transcript 4 — Lead Qualification

**Expected behaviour:** The AI asks structured qualification questions and
produces a qualification summary.

**How to reproduce:**
`python -m src.main --script test_transcripts/scripts/04_lead_qualification.txt`

> Representative sample run.

---

```
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  LLM provider: anthropic

Assistant: Hi, thanks for messaging Bloom Aesthetics Clinic! I'm Bloom
Assistant, the clinic's virtual assistant. How can I help you today?

Customer: Hi, how do I book an appointment with you?

Assistant: Happy to help! You can book with us in three ways: via WhatsApp,
through the booking form on our website, or by phone. Please note that Botox
and filler bookings require a £50 deposit, which is then deducted from your
final treatment price.

Assistant: Is there anything else I can help with? If not, I'd love to ask a
couple of quick questions so we can point you in the right direction.

Customer: No that's everything, thanks

Assistant: Great — just a couple of quick questions, then. To help us
recommend the right next step — which treatment are you most interested in?

Customer: I'm interested in dermal fillers for my lips

Assistant: Have you had this (or a similar) treatment before, or would this
be your first time?

Customer: It would be my first time having fillers

Assistant: And when are you hoping to come in? (For example: this week, this
month, or just exploring for now.)

Customer: I'm hoping to come in within the next couple of weeks

Assistant: Thank you — that's really helpful. I've noted everything down and
a member of our team will follow up to help you book. Have a lovely day!

Generating conversation summary...

============================================================
CONVERSATION SUMMARY
============================================================
Customer intent : Wants to book a lip dermal filler appointment and asked
                  how booking works.
Key details     :
  - Treatment interest: dermal fillers (lips)
  - Prior experience: new — first-time filler client
  - Timeframe: soon — within the next couple of weeks
  - Lead quality: hot
  - Was informed booking requires a £50 deposit for fillers.
SOP gaps        :
  - None identified
Escalated       : No
Next action     : Call the customer to book a lip filler appointment within
                  the next two weeks and take the £50 deposit. As a
                  first-time client, offer the free consultation.
============================================================

Full transcript saved to: logs/transcripts/session_20260523_144530_d4e5f6a1b2c3.md
```

**Structured qualification record produced by Stage 2** (passed into the
summary; also viewable in the saved transcript):

```json
{
  "treatment_interest": "Dermal fillers (lips)",
  "prior_experience": "new",
  "timeframe": "soon (this month)",
  "lead_quality": "hot",
  "notes": "First-time filler client wanting lip fillers within two weeks; good consultation opportunity."
}
```

---

### What this transcript demonstrates

- **Clean stage transition.** Once the customer has no more questions, the
  workflow moves from Stage 1 (FAQ) to Stage 2 (Qualification).
- **Three structured questions.** Treatment interest, prior experience, and
  timeframe — asked one at a time, in a fixed order, so data is consistent
  across leads.
- **A structured qualification record.** Free-text answers are converted into
  a clean record with a `lead_quality` rating the clinic can prioritise on.
- **Grounded throughout.** The booking answer (£50 deposit, three channels)
  still comes only from the SOP.
