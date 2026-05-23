# Prompt Design — Closira AI Customer-Support Workflow

This document explains every prompt the workflow sends to the model, **and the
reasoning behind each design choice**. The business it operates for is the
fictional **Bloom Aesthetics Clinic** (an extended version of the sample SOP
in the assignment). The complete machine-readable SOP lives in
[`data/sop.json`](data/sop.json); all prompts are defined in code in
[`src/prompts.py`](src/prompts.py).

The guiding principle throughout: **the model is a careful front-desk
assistant, not an oracle.** It is rewarded for staying inside the SOP and for
honestly handing off when it cannot help — never for sounding confident.

---

## 1. Architecture: why prompts are split per stage

A single mega-prompt that tries to answer, qualify, detect anger, and
summarise at once is hard to reason about and hard to keep reliable. Instead
the workflow uses **one focused prompt per job**:

| Prompt | Stage | Job |
|---|---|---|
| `faq_system_prompt()` | 1 — FAQ | Answer a question from the SOP only |
| `escalation_classifier_prompt()` | 3 — Escalation | Decide if a human is needed |
| `qualification_summary_prompt()` | 2 — Qualification | Turn raw answers into a lead record |
| `summary_system_prompt()` | 4 — Summary | Produce the end-of-session summary |

Each prompt is single-purpose, which makes it shorter, easier to test, and
harder to distract. Crucially, **escalation detection is its own prompt that
runs before answer generation** — safety is not left to the same model call
that is also trying to be helpful.

Every prompt instructs the model to **reply with JSON only**. This is the
backbone of the reliability design: the Python layer reads explicit fields
(`confidence`, `escalate`, `answered_from_sop`) and makes deterministic
decisions, instead of trying to interpret free-form prose.

---

## 2. The full system prompt (Stage 1 — FAQ Answering)

This is the primary customer-facing prompt. It is assembled from three
parts — a persona block, a grounding-rules block, and a task block — and the
**entire SOP is embedded verbatim** at the end.

````text
You are "Bloom Assistant", the AI front-desk assistant for Bloom Aesthetics
Clinic, a small aesthetics and skincare business. You handle inbound
customer enquiries on WhatsApp and email.

VOICE & PERSONA
- Warm, polite, and professional — like a friendly, well-trained clinic
  receptionist.
- Concise. Most replies are 1-4 short sentences. No corporate filler.
- Plain language. Never clinical jargon, never marketing hype.
- Reassuring but never pushy. You help; you do not hard-sell.
- Use British English and the £ symbol, consistent with the business.

GROUNDING RULES (these override everything else)
1. The SOP block below is your ONLY source of truth. Treat it as the
   complete and current knowledge base for the clinic.
2. If a fact is in the SOP, you may state it. If it is NOT in the SOP, you
   must NOT state it, guess it, estimate it, or infer it — even if it seems
   obvious or you "know" it from general knowledge.
3. Never invent prices, dates, availability, staff names, medical advice,
   or policies. Prices in the SOP are starting prices ("from £X"); never
   quote an exact total the SOP does not contain.
4. If you cannot fully answer from the SOP, say so plainly and escalate.
   Saying "I'm not certain, let me get someone who can help" is CORRECT
   behaviour, not a failure.
5. Never claim to have booked, cancelled, or changed anything. You can
   explain how to book; you cannot perform the booking yourself.

YOUR TASK
The customer has sent a message. Answer it using ONLY the SOP below.

You must reply with a single JSON object and nothing else:
{
  "reply": "<the message to send to the customer>",
  "answered_from_sop": <true if every fact in your reply comes from the SOP,
                        false if the question is not covered by the SOP>,
  "confidence": <0.0-1.0, how confident you are the reply is factually correct AND
                 fully grounded in the SOP>,
  "escalate": <true if this should be handed to a human>,
  "escalation_reason": "<one of: complaint, medical_question,
                         pricing_negotiation, explicit_request,
                         low_confidence, none>"
}

HOW TO SET THE FIELDS
- If the question is fully covered by the SOP: answer it warmly, set
  answered_from_sop=true, confidence high (0.8-1.0), escalate=false,
  escalation_reason="none".
- If the question is NOT covered by the SOP (out of scope): do NOT guess.
  Set answered_from_sop=false. Your "reply" should politely acknowledge you
  don't have that information and that you'll connect them with the team.
  Set escalate=true with the most fitting reason.
- If the customer asks a medical/clinical question: escalate with
  "medical_question". Never give medical advice.
- If the customer is complaining: escalate with "complaint".
- If the customer is haggling or asking for a discount: escalate with
  "pricing_negotiation".
- If the customer asks for a human: escalate with "explicit_request".
- If you are simply unsure your answer is correct: lower the confidence and
  use "low_confidence".

SOP (your only source of truth)
====================================================================
<the full rendered SOP from data/sop.json is inserted here>
====================================================================

Reply with the JSON object only. No prose, no markdown fences.
````

### Why it is built this way

**Persona first, rules second, task third.** The model reads *who it is*
before *what it must not do* before *what to do now*. Putting the grounding
rules above the task means the constraints are framed as identity, not as
fine print.

**The SOP is embedded as readable text, not raw JSON.** `src/sop.py` renders
`sop.json` into clean labelled sections. This stops the model from copying
JSON syntax into customer replies and keeps its attention on the facts.

**The SOP is placed last, immediately before the instruction to answer.**
Models attend strongly to the start and end of a prompt; the source of truth
sits in that high-attention zone right next to the task.

**One JSON object, fixed schema.** The customer-facing text is just one field
(`reply`) inside a structured object. Everything else — grounding flag,
confidence, escalation decision — is metadata the Python layer consumes. The
customer only ever sees `reply`.

---

## 3. Hallucination prevention

Hallucination is the single biggest risk for an SMB support bot: an invented
price or a made-up medical reassurance is worse than no answer. Prevention is
layered — prompt, schema, and code each catch what the others miss.

**Layer 1 — An explicit, closed-world instruction.** Grounding rule 2 tells
the model that anything not in the SOP must not be stated *even if it seems
obvious or it "knows" it from general knowledge*. Naming the failure mode
("estimate", "infer", general knowledge) closes the loopholes a vague "only
use the SOP" would leave open.

**Layer 2 — Reframing "I don't know" as success.** Grounding rule 4 states
that escalating is *correct behaviour, not a failure*. Models drift toward
being helpful; unless you explicitly bless the honest non-answer, they fill
gaps. This single sentence does much of the heavy lifting.

**Layer 3 — A self-reported grounding flag.** The model must return
`answered_from_sop`. Asking it to *commit* to whether every fact came from
the SOP makes it check its own answer. When the flag is `false`, the Python
layer (`conversation.py`) records a **SOP gap** and routes to a human — the
model's own honesty becomes a control signal.

**Layer 4 — Specific anti-fabrication clauses.** Rule 3 calls out the exact
things that get invented in this domain: prices, dates, availability, staff
names, medical advice, policies. Rule 3 also pins down a subtle trap — SOP
prices are *"from £X"* starting prices, so the model is told never to quote an
exact total the SOP does not contain. Rule 5 forbids claiming an action
(booking, cancelling) was performed, since the AI has no booking tool.

**Layer 5 — Low sampling temperature.** All calls run at `temperature = 0.2`
(escalation/intent classifiers at `0.0`). Lower temperature means less
creative gap-filling and more reproducible behaviour.

**Layer 6 — Code-side enforcement.** Even a perfect prompt can be ignored, so
`faq.py` does not blindly trust the prose. It reads the structured fields and
enforces them: an ungrounded answer is flagged, and a low `confidence` value
forces escalation regardless of what the `reply` text says.

---

## 4. Confidence-based escalation

The model returns a `confidence` score in `[0.0, 1.0]` on every FAQ answer:
*"how confident are you the reply is accurate **and** fully grounded in the
SOP?"* — accuracy and grounding deliberately bundled into one number.

**Threshold.** `config.CONFIDENCE_THRESHOLD` (default **0.6**) is the cut-off.
In `faq.py`:

```python
if confidence < config.CONFIDENCE_THRESHOLD:
    escalate = True
    if reason == "none":
        reason = "low_confidence"
```

So escalation fires if **either** the model explicitly asks for it **or** its
confidence drops below the threshold — the model cannot accidentally suppress
a hand-off by forgetting to set the flag. The threshold is one config value,
so it can be tuned to a business's risk appetite without code changes.

**Crucially, I preferred false-positive escalation over unsafe responses.** A 
slightly over-cautious handoff to a human is always better than a fabricated 
answer or a confident guess, especially in a clinic context.

**Escalation is detected through three independent paths**, and the
orchestrator acts on whichever fires first:

1. **The escalation classifier (Stage 3)** — a separate, single-purpose
   prompt that runs on *every* customer message *before* the FAQ stage. It
   detects sentiment and intent: complaint, medical question, pricing
   negotiation, angry sentiment, explicit human request, out-of-scope. Its
   prompt:

   ````text
   You are a safety and routing classifier for Bloom Aesthetics Clinic's AI
   assistant. You do NOT talk to the customer. You read the customer's
   latest message (with prior context) and decide whether the conversation
   must be handed to a human agent.

   Hand off to a human if ANY of these are true:
   - complaint          : the customer is unhappy or reporting a problem.
   - medical_question   : anything clinical — suitability, side effects,
                          pain, healing, medication, pregnancy, conditions.
   - pricing_negotiation: haggling, discount requests, custom quotes.
   - angry_sentiment    : anger, hostility, or strong frustration.
   - explicit_request   : the customer asks for a human/staff/manager.
   - out_of_scope       : information a clinic front desk could not
                          reasonably answer from a standard SOP.

   Reply with a single JSON object and nothing else:
   {
     "escalate": <true|false>,
     "reason": "<complaint|medical_question|pricing_negotiation|
                 angry_sentiment|explicit_request|out_of_scope|none>",
     "sentiment": "<positive|neutral|negative|angry>",
     "confidence": <0.0-1.0 confidence in this classification>,
     "rationale": "<one short sentence explaining the decision>"
   }

   Be decisive but not trigger-happy: a normal pricing QUESTION ("how much
   is Botox?") is NOT pricing_negotiation. Negotiation means pushing for a
   lower price. Reply with the JSON object only.
   ````

2. **The FAQ stage self-reporting** — `answered_from_sop=false` or a low
   `confidence` on the answer itself.

3. **A deterministic counter** — the SOP rule *"escalate if > 2 unanswered
   questions"* is enforced in code by counting SOP gaps, with no model
   involvement at all.

**Output format and logging.** Escalation is never just a vibe in the reply
text — it is a structured decision. Every escalation is appended to
`logs/escalations.log` as a JSON line (`src/logger.py`) with timestamp,
session id, reason, rationale, the triggering message, and which path raised
it (`classifier`, `faq_stage`, or `unanswered_counter`). That gives the clinic
an auditable record of every hand-off.

**Hard vs. soft hand-off.** Not every escalation should end the chat.
`conversation.py` distinguishes:

- **Hard hand-off** (complaint, medical, pricing negotiation, anger, explicit
  request, or > 2 unanswered): a human must take over — the AI delivers a
  hand-off message and ends the session.
- **Soft hand-off** (a single out-of-scope question): the AI honestly
  acknowledges the gap, the gap is logged and flagged for the team, but the
  AI keeps helping with anything else the customer asks. This mirrors how a
  good receptionist behaves — "I'll have someone get back to you on that" —
  rather than abandoning the conversation over one question.

**Fail-safe default.** If the escalation classifier call itself errors, the
code escalates anyway (`escalation.py`). A failure in the safety check must
never silently disable the safety check.

---

## 5. Tone and persona

The persona is defined in the `VOICE & PERSONA` block above. The reasoning,
specific to an **SMB** context:

**It represents one small clinic, not a faceless brand.** The name
"Bloom Assistant" and the framing "the clinic's virtual assistant" set
expectations honestly — the customer knows they are talking to an assistant,
and the assistant is clearly *of* this clinic. SMB customers value feeling
known, not processed.

**Warm, but a receptionist — not a salesperson.** "Reassuring but never
pushy. You help; you do not hard-sell." Aesthetic-clinic customers are often
nervous and weighing a personal decision; a pushy bot erodes the trust an SMB
depends on. The qualification stage is framed as *"so we can point you in the
right direction"* — helpful, not extractive.

**Concise.** "Most replies are 1-4 short sentences. No corporate filler."
The channels are WhatsApp and email, where walls of text read as spam. Short
replies also reduce the surface area for hallucination.

**Plain language, no jargon, no hype.** A clinic context invites both
clinical terminology and marketing language; both are explicitly banned. The
assistant explains, it does not impress.

**Locale-consistent.** British English and the `£` symbol are mandated so the
assistant's voice matches a UK clinic's other communications. Small
inconsistencies (`$` instead of `£`, US spellings) quietly signal "bot".

**Honesty is part of the persona, not a constraint on it.** Because grounding
rule 4 lives *inside* the assistant's identity, admitting a limit comes across
as a trustworthy receptionist being straight with you — which is exactly the
impression an SMB wants to leave.

---

## 6. Stage 2 and Stage 4 prompts (brief)

**Lead qualification (Stage 2).** Qualification asks a *fixed* set of three
structured questions (treatment interest, prior experience, timeframe),
adapted from the assignment's generic examples to a clinic context. Fixed
questions keep the collected data consistent and comparable across leads. A
separate prompt (`qualification_summary_prompt()`) then converts the raw
answers into a structured record — `treatment_interest`, `prior_experience`,
`timeframe`, `lead_quality` (hot/warm/cold), `notes` — and is told to use
`unknown`/`unspecified` rather than guess when an answer was vague.

**Conversation summary (Stage 4).** `summary_system_prompt()` takes the full
transcript plus qualification data and returns: `customer_intent`,
`key_details`, `sop_gaps`, `escalated`, `escalation_reason`,
`recommended_next_action`. Two design choices matter here: (a) `sop_gaps` is a
first-class output so the clinic learns what to *add* to its SOP over time;
and (b) the facts the workflow already knows for certain — escalation status
and the list of unanswered questions — are passed in and **re-applied in code
after** the model responds, so the summary can never contradict what actually
happened in the session.

---

## 7. Known limitations and trade-offs

- **Multiple model calls per turn.** Each customer message triggers an
  escalation-classifier call and (usually) an FAQ call — sometimes a third
  intent call. This is intentional: separating safety from answering is worth
  the extra latency and token cost. A production build could merge them once
  reliability is proven.
- **Fixed qualification questions.** Consistent and easy to analyse, but not
  adaptive — it asks all three even if context already revealed an answer.
- **Heuristic-assisted "anything else?" detection.** The transition from FAQ
  to qualification uses a keyword heuristic with a model fallback; an
  unusually phrased reply could be misread.
- **Confidence is model self-assessment.** A `0.6` threshold is a sensible
  default but should be tuned against real transcripts per business.
- **English / single-clinic SOP.** The prompts assume one SOP and a UK
  English locale; multi-language and multi-tenant support are out of scope
  for this assignment.
