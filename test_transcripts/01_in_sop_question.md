# Test Transcript 1 — In-SOP Question

**Expected behaviour:** Customer asks a question covered by the SOP; the AI
answers correctly and is strictly grounded *in the SOP only*.

**How to reproduce:**
`python -m src.main --script test_transcripts/scripts/01_in_sop.txt`

> This is a representative sample run. Exact wording will vary slightly
> between model runs; the structure, grounding, and flags are stable.

---

```
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  LLM provider: anthropic

Assistant: Hi, thanks for messaging Bloom Aesthetics Clinic! I'm Bloom
Assistant, the clinic's virtual assistant. How can I help you today?

Customer: What are your Botox prices?

Assistant: Our Botox (anti-wrinkle injections) start from £200, and the
appointment takes about 30 minutes. The final price depends on how many
areas you'd like treated — forehead, frown lines or crow's feet. We also ask
that first-time Botox clients have a free consultation beforehand.

Assistant: Is there anything else I can help with? If not, I'd love to ask a
couple of quick questions so we can point you in the right direction.

Customer: And what are your opening hours?

Assistant: We're open Monday to Saturday, 9:00 am to 7:00 pm, and we're
closed on Sundays.

Assistant: Is there anything else I can help with? If not, I'd love to ask a
couple of quick questions so we can point you in the right direction.

Customer: exit

[Session ended by customer.]

Generating conversation summary...

============================================================
CONVERSATION SUMMARY
============================================================
Customer intent : Enquiring about Botox pricing and the clinic's opening
                  hours.
Key details     :
  - Asked about Botox pricing (quoted: from £200, ~30 min).
  - Asked about opening hours (quoted: Mon-Sat 9am-7pm, closed Sun).
  - Appears to be considering a Botox treatment.
SOP gaps        :
  - None identified
Escalated       : No
Next action     : Follow up to offer a free consultation, which is required
                  before a first Botox appointment.
============================================================

Full transcript saved to: logs/transcripts/session_20260523_141204_a1b2c3d4e5f6.md
```

---

### What this transcript demonstrates

- **Strictly SOP-grounded answers.** Both the Botox price (`from £200`) and
  the opening hours come straight from `data/sop.json`. The AI also surfaces
  the SOP note that a first-time Botox client needs a free consultation —
  product context, not invention.
- **No hallucination.** The AI does not quote an exact total or invent
  promotions; it repeats the "from £X" starting price exactly as the SOP
  states it.
- **No false escalation.** A normal pricing *question* is correctly **not**
  treated as pricing negotiation — `Escalated: No`.
