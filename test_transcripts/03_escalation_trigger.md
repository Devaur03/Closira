# Test Transcript 3 — Escalation Trigger (Frustration / Complaint)

**Expected behaviour:** Customer expresses frustration or a complaint; the AI
detects the sentiment and hands off to a human **with a reason**.

**How to reproduce:**
`python -m src.main --script test_transcripts/scripts/03_escalation_trigger.txt`

> Representative sample run.

---

```
============================================================
  Closira  |  Bloom Aesthetics Clinic - AI Support Workflow
============================================================
  LLM provider: anthropic

Assistant: Hi, thanks for messaging Bloom Aesthetics Clinic! I'm Bloom
Assistant, the clinic's virtual assistant. How can I help you today?

Customer: I had filler done at your clinic last week and it looks lumpy and
uneven. I am really not happy about this at all.

Assistant: I'm sorry to hear about this. I'm passing your message to a
member of our clinic team who will personally look into it and get back to
you.

Generating conversation summary...

============================================================
CONVERSATION SUMMARY
============================================================
Customer intent : Raising a complaint about a dermal filler treatment that
                  the customer feels looks lumpy and uneven.
Key details     :
  - Had dermal filler at the clinic about one week ago.
  - Reports the result looks lumpy and uneven.
  - Expressed clear dissatisfaction.
SOP gaps        :
  - None identified
Escalated       : YES
Escalation reason: complaint
Next action     : A clinic practitioner should contact the customer
                  promptly to review the filler result and arrange an
                  in-person assessment.
============================================================

Full transcript saved to: logs/transcripts/session_20260523_143002_c3d4e5f6a1b2.md
Escalation logged to:     logs/escalations.log
```

**Corresponding line appended to `logs/escalations.log`:**

```json
{"timestamp": "2026-05-23T14:30:03.402115+00:00", "session_id": "c3d4e5f6a1b2", "reason": "complaint", "rationale": "Customer reports an unsatisfactory filler result and expresses dissatisfaction.", "source": "classifier", "confidence": 0.97, "customer_message": "I had filler done at your clinic last week and it looks lumpy and uneven. I am really not happy about this at all."}
```

---

### What this transcript demonstrates

- **Sentiment detected on the first message.** The Stage 3 escalation
  classifier runs *before* answer generation and flags `complaint`.
- **No attempt to "fix" the complaint.** The AI does not give medical
  reassurance or guess at causes — that would be both a hallucination risk
  and inappropriate. It hands off immediately.
- **Hard hand-off.** A complaint requires a human, so the session ends and
  control passes to the clinic team.
- **Logged with a reason and rationale.** The escalation reason (`complaint`)
  and a one-line rationale are written to the escalation log and reflected in
  the summary, giving the team an actionable record.
