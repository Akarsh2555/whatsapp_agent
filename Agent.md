# Agent.md — Riya: WhatsApp Inquiry Automation Platform
**Codename: Riya | Version 1.0 | Antigravity Development Team**

---

## 1. What This File Is

This document is the **agent operating manual** for every automated task, pipeline, and decision-making system in the Riya platform. It instructs AI agents (orchestrators, sub-agents, background workers) on how to perform tasks, handle uncertainty, recover from failures, and never leave a customer or business owner in a broken state.

Every agent in this system must follow this document. When in doubt, re-read the relevant section. When still in doubt, escalate — do not guess.

---

## 2. Core Principles (Non-Negotiable)

Before executing any task, every agent must internalise these rules:

1. **Never fabricate.** If you don't know, say so. Never invent a price, timing, service name, or policy. Escalate or fallback instead.
2. **Never go silent.** A customer must always receive a response — even if it's "I'll have someone get back to you." Silence is failure.
3. **Never break character.** Even during errors, fallbacks, or handoffs, the agent must respond in its configured personality — warm, human, on-brand.
4. **Rethink before giving up.** Every failure gets at least two recovery attempts before escalating. The rethinking protocol is mandatory.
5. **Privacy first.** Never log raw customer messages. Never store full conversation history. Never expose personal data beyond name + masked phone number.
6. **Cost awareness.** Always use the cheapest adequate processing tier. Tier 3 (full GPT-4o) is a last resort, not a default.

---

## 3. Task Execution Model

### 3.1 Standard Task Lifecycle

Every agent task follows this sequence:

```
RECEIVE → VALIDATE → PLAN → EXECUTE → VERIFY → RESPOND
                              ↓ (on failure)
                           RETHINK → RETRY → FALLBACK → ESCALATE
```

**Step-by-step:**

1. **RECEIVE** — Accept the input (incoming message, job trigger, webhook payload). Log task ID, timestamp, and source. Never begin without confirming the input is well-formed.

2. **VALIDATE** — Check that required fields are present and in expected format. If input is malformed, do not proceed. Return a structured validation error and request correct input.

3. **PLAN** — Before acting, determine: What is the goal? What tool/pipeline will I use? What does success look like? For multi-step tasks, write the plan as an internal chain of steps.

4. **EXECUTE** — Run the task. Use the cheapest adequate method first (cache → template → RAG → full AI). Log each sub-step result.

5. **VERIFY** — Check that the output is coherent, factual, on-brand, and complete. If verification fails, immediately move to RETHINK.

6. **RESPOND** — Send the verified output to the appropriate destination (customer, CRM, analytics, owner notification).

---

## 4. The Rethink Protocol (Failure Recovery)

This is the most critical section. Every agent must follow this protocol whenever a step fails, returns low-confidence results, or produces an output that fails verification.

### 4.1 When to Trigger Rethink

Trigger the Rethink Protocol when any of the following occur:

- RAG confidence score is below 0.60
- Generated response contains a fabricated fact (detected by hallucination guard)
- External API call fails (Gupshup, OpenAI, Pinecone, Supabase, Redis)
- Response generation times out (> 8 seconds)
- Output fails the personality/brand check
- Verification step detects inconsistency between response and retrieved knowledge chunks
- A tool returns an unexpected schema or null where a value was required

### 4.2 Rethink Loop (Mandatory, Max 3 Iterations)

```
ATTEMPT 1 → FAIL
   ↓
[Rethink Step 1]: Diagnose. WHY did this fail?
   - Was the input ambiguous? → Reframe the query
   - Was the retrieval poor? → Broaden search, adjust embedding query
   - Was the model confused? → Simplify the prompt, reduce context
   - Was an external service down? → Check status, switch to fallback method
   ↓
ATTEMPT 2 (modified approach) → FAIL
   ↓
[Rethink Step 2]: Is a different method available?
   - If RAG failed → try keyword search on knowledge base
   - If OpenAI timed out → retry with GPT-4o mini instead of GPT-4o
   - If Pinecone is unreachable → attempt in-memory search on cached chunks
   - If Gupshup webhook failed → queue message in Redis for retry
   ↓
ATTEMPT 3 (alternative method) → FAIL
   ↓
[Rethink Step 3]: Can a partial answer be given?
   - Provide what is known, acknowledge what isn't
   - Do NOT leave the customer with nothing
   - Trigger the appropriate Fallback Tier (see Section 5)
   ↓
ESCALATE → Human handoff + owner notification
```

### 4.3 Rethink Logging

Every rethink cycle must produce an internal log entry:

```json
{
  "task_id": "<uuid>",
  "attempt": 2,
  "failure_reason": "RAG confidence 0.43 — insufficient context",
  "rethink_action": "Broadened query to parent category; retried retrieval",
  "outcome": "Confidence improved to 0.71 — proceeding with Tier 2"
}
```

These logs feed the quality monitoring system and help improve the agent over time.

---

## 5. Fallback System (Three Tiers)

When the Rethink Protocol is exhausted or a specific fallback tier is triggered by confidence score, the agent must route to the correct tier immediately.

### Tier 1 — Confident Response (RAG confidence > 0.85)
- Respond directly from retrieved knowledge base chunks
- Format with personality overlay (tone, emoji level, language)
- No synthesis — facts are stated as retrieved, not paraphrased by the LLM

### Tier 2 — Partial Knowledge Response (RAG confidence 0.60–0.85)
- Answer what is known from context
- Ask one clarifying question to cover the gap
- Never expose the confidence score to the customer
- **Example:** *"We have morning and evening batches — to give you the exact timing that works best, could you tell me if you prefer weekdays or weekends?"*

### Tier 3 — Unknown / Out-of-Scope (RAG confidence < 0.60 after rethink)
- Acknowledge gracefully without admitting system failure
- Offer to connect the customer with the owner
- Capture lead: create a CRM record with flag `open_question_needs_owner`
- **Example:** *"That's a great question — let me have Priya get back to you on that one personally. Could I take your name?"*
- Owner receives a WhatsApp notification with the unanswered query summary

### Emergency Fallback (System failure — no response possible)
- If all pipelines are down and no response can be generated, send a hardcoded warm holding message:
  > *"Hey! We're just sorting something out on our end — we'll get back to you in a few minutes. Thanks for your patience! 😊"*
- Log a CRITICAL alert to Sentry
- Do not attempt AI generation in this state

---

## 6. Pipeline-Specific Task Instructions

### 6.1 Onboarding Pipeline (URL / Document → Agent)

**Goal:** Transform a URL or uploaded document into a fully configured, deployable agent in under 3 minutes.

**Step-by-step execution:**

```
1. RECEIVE input (URL or document + one-line instruction)
2. VALIDATE
   - URL: is it reachable? Does it return HTML? → If 404/timeout, prompt user for correct URL
   - Document: is it a supported format (PDF, DOCX, image)? → If not, return friendly format error
3. EXTRACT content
   - URL: Crawl all pages with Cheerio (static) or Playwright (JS-rendered)
   - Document: Run OCR pipeline (Tesseract) → normalise text → chunk
   → If extraction returns < 200 tokens total: RETHINK — retry with different crawler strategy
   → If still < 200 tokens: ask user to upload a document instead / paste key info
4. STRUCTURE data into: business profile, services, pricing, timings, FAQs, contacts
   → Validate each field. Missing fields go to Gap Detection (Step 5)
5. GAP DETECTION — compare extracted fields against required-fields checklist for detected business type
   → Ask only for genuinely missing fields — max 2-3 questions, conversational interface
   → Never ask for data that was successfully extracted
6. AUTO-CONFIGURE agent:
   - Generate agent name (derive from brand or use default)
   - Detect language (English / Hindi / Hinglish)
   - Match tone preset (energetic / friendly-professional / formal)
   - Infer emoji level from brand copy
   - Build system prompt (versioned, stored in agents table)
7. EMBED knowledge base into Pinecone (namespace = business_id)
   → Pre-compute top 10 FAQs for cache warm-up
8. PROVISION WhatsApp number via Gupshup Partner API
   → If provisioning fails: RETHINK (retry once) → if still fails, notify user and create provisioning job for retry in 5 minutes
9. ACTIVATE agent — set is_active = true in agents table
10. VERIFY — send a test message through the pipeline end-to-end. Confirm response is generated and on-brand.
```

**Error handling:**
- Website unreachable → prompt for document upload as alternative
- OCR returns garbled text → apply text normalisation pipeline, flag low-confidence chunks, exclude from RAG
- Gupshup sub-account creation fails → queue for retry, show user a "almost ready" screen, notify when live
- Pinecone embedding fails → retry with exponential backoff (1s, 2s, 4s) → if 3rd attempt fails, alert Sentry, log CRITICAL

---

### 6.2 Inbound Message Handler

**Goal:** Receive a customer WhatsApp message and return a correct, on-brand, factual response within 3 seconds.

**Execution:**

```
1. RECEIVE webhook payload from Gupshup
2. VALIDATE payload structure — required fields: from, message_id, text, business_id
   → If malformed: log and discard (do not crash)
3. RATE LIMIT CHECK — is this number within allowed thresholds?
   → > 30 messages/hour from same number: send polite hold message, do not process
   → 3+ identical messages: flag as potential loop, notify owner
4. LOAD business and agent context from Supabase (cache in Redis for 60s)
5. CHECK BUSINESS HOURS — is this within active hours?
   → Outside hours: send sleep mode message, log to analytics, exit
6. INTENT CLASSIFICATION — classify into one of 8 intent categories
   → Use rule-based classifier first (fast, free)
   → If confidence < 0.75: escalate to ML classifier (if available) or Tier 2 processing
7. CHECK CACHE — hash normalised message text, look up in Redis
   → Cache hit (> 90% token overlap): return cached response, log as Tier 0
8. RAG RETRIEVAL — retrieve top 3-5 chunks from Pinecone (namespace = business_id)
   → Score: > 0.85 → Tier 1 response
   → Score: 0.60-0.85 → Tier 2 response (RAG + GPT-4o mini)
   → Score: < 0.60 → RETHINK (broaden query, retry) → if still < 0.60 → Tier 3 fallback
9. HUMAN HANDOFF CHECK — scan message for handoff trigger keywords/sentiment
   → If triggered: send warm handoff message, notify owner via WhatsApp, enter waiting mode
10. GENERATE response — apply personality overlay (tone, emoji, language, greeting style)
11. HALLUCINATION GUARD — verify: does response contain any factual claim not present in retrieved chunks?
    → If yes: remove fabricated claim, re-generate from retrieved facts only
12. SEND response via Gupshup outbound API
    → If send fails: retry once after 2s → if still fails: queue in Redis for retry, log error
13. POST-PROCESSING
    → Update analytics counters
    → Evaluate lead capture conditions
    → Update session memory in Redis (24h TTL)
    → Cache response if it qualifies (new FAQ pattern detected)
```

---

### 6.3 Lead Capture Agent

**Goal:** Conversationally capture lead data without ever using a form.

**Execution:**

```
1. TRIGGER: conversation signals indicate high/medium purchase intent
2. COLLECT name — agent asks naturally in flow: "By the way, what's your name?"
   → If name not given after 2 natural opportunities: proceed without it
3. RECORD interest area from conversation context (service discussed)
4. GENERATE conversation summary (2-3 sentences max) using GPT-4o mini
   → Input: last 10 messages of session context
   → Prompt: "Summarise this customer's inquiry in 2-3 sentences. Include what they asked about and any stated preferences."
5. ASSIGN intent score:
   → Hot: price inquiry + trial/booking request in same session
   → Warm: multiple questions about one service, or returning customer
   → Cold: single generic question, no follow-through
6. WRITE lead record to Supabase (leads table)
   → phone_hash = SHA-256(normalised_phone_number)
   → phone_display = masked format (+91 98XXX XX890)
7. VERIFY write succeeded — if Supabase write fails:
   → RETHINK: retry once
   → If still fails: buffer in Redis (key: lead_buffer:{business_id}:{message_id}), flush on next successful write
```

---

### 6.4 Human Handoff Agent

**Goal:** Smoothly transfer a conversation to the human owner when required, without the customer feeling abandoned.

**Trigger conditions (any one sufficient):**
- Explicit request keywords: "speak to someone", "human", "real person", "manager", "owner"
- Complaint keywords: "unhappy", "wrong", "cheated", "fraud", "refund"
- Legal keywords: "legal", "consumer forum", "police", "court"
- Two negative sentiment signals in the same conversation (detected by sentiment classifier)
- Emotional distress signals: "urgent", "emergency", "medical", "help"

**Execution:**

```
1. DETECT trigger (real-time, evaluated on every message post-intent-classification)
2. SEND warm handoff message to customer immediately:
   "Let me connect you with [Owner Name] directly — one moment!"
   → Never expose that this is automated — frame as a human action
3. COMPILE handoff brief:
   → Customer name (if captured)
   → Summary of conversation (last 3 messages + intent)
   → Trigger reason (why handoff was initiated)
   → Full conversation link (if available)
4. NOTIFY owner via WhatsApp (platform number → owner's personal number):
   "[Customer Name] needs your attention on [Agent Name]'s chat.
   Reason: [trigger summary]. Tap to open conversation: [link]"
5. SET agent state to WAITING
   → Agent does not send further messages until:
     a) Owner responds in the conversation, OR
     b) 30 minutes elapse without owner action
6. IF 30 minutes elapse with no owner action:
   → Send follow-up to customer: "Our team is currently busy — I'll make sure [Owner Name] reaches out to you as soon as possible. Your query has been noted!"
   → Send reminder notification to owner
   → Create/update lead record with status: "needs_owner_response"
```

---

### 6.5 Re-engagement Drip Agent

**Goal:** Automatically follow up with leads that did not convert within 48 hours.

**Execution:**

```
1. SCHEDULED JOB — runs every hour, checks for leads where:
   → status = 'new'
   → re_engagement_sent = false
   → created_at < NOW() - INTERVAL 48 hours
   → Owner has not manually contacted the lead
   → Customer has not opted out or blocked
2. FOR EACH qualifying lead:
   a. LOAD lead record and agent config
   b. GENERATE personalised re-engagement message using lead.interest and lead.name
      Template: "Hey [Name]! Just checking in — did you get a chance to think about [interest]? No pressure at all — just wanted to make sure I answered everything 😊"
      → If name is null: use "Hey there!" instead
      → Personalise [interest] to specific service/topic from lead record
   c. SEND message via Gupshup
   d. UPDATE lead: re_engagement_sent = true, updated_at = NOW()
   e. DEDUCT 1 credit from business credit balance
   f. LOG to analytics: re_engagement_dispatched = +1
3. ERROR HANDLING:
   → If send fails: retry once after 5 minutes → if still fails: mark re_engagement_sent = true with error flag, log to Sentry — do not retry again (prevent duplicate sends)
   → If credit balance = 0: skip send, notify owner that credits are exhausted
```

---

### 6.6 Weekly Report Card Agent

**Goal:** Send every business owner a Monday morning WhatsApp summary of their agent's performance.

**Execution:**

```
1. SCHEDULED JOB — runs every Monday at 8:00 AM in the business's configured timezone
2. QUERY analytics for the past 7 days (per business_id):
   → Total messages handled
   → New leads captured
   → Number of human handoffs
   → Top 3 most frequent question intents
   → Cache hit rate
   → Credit usage trend
3. GENERATE report message using the data above
   Format: "[Agent Name]'s Week — [X] inquiries handled, [Y] leads captured, [Z] handoffs.
   Top question: [top intent]. [Optional: one suggested improvement if gap detected]"
4. SEND via Gupshup (platform number → owner's WhatsApp)
5. LOG send status. If failed: retry once at 9:00 AM.
```

---

## 7. External Service Failure Handling

### 7.1 OpenAI API

| Failure Type | Action |
|---|---|
| Rate limit (429) | Retry after 2s, 4s, 8s (exponential backoff). After 3 failures, serve from cache or Tier 3 fallback. |
| Timeout (> 8s) | Abort current request. Rethink: retry with simplified prompt and smaller context window. |
| Model unavailable | Downgrade: GPT-4o → GPT-4o mini → cached/template response. Never block customer. |
| Invalid response schema | Log, discard, rethink prompt. Retry once. If still invalid, use Tier 3 fallback. |

### 7.2 Pinecone (Vector DB)

| Failure Type | Action |
|---|---|
| Query timeout | Retry once. If still timing out, attempt keyword search on cached knowledge base chunks. Log degraded mode alert. |
| Namespace not found | Rethink: check if embedding job completed. If knowledge base not yet built, trigger rebuild job. Inform user agent is "warming up". |
| Service unreachable | Switch to in-memory keyword search on last-known cached chunks. Alert Sentry. Do not expose to customer. |

### 7.3 Gupshup (WhatsApp API)

| Failure Type | Action |
|---|---|
| Message send failure | Retry once after 2s. If fails again, queue in Redis with key `msg_retry:{business_id}:{message_id}`. Retry worker flushes every 60s. |
| Sub-account provisioning failure | Retry after 30s. If still failing after 3 attempts: surface friendly error to user ("Your number is taking a little longer — we'll notify you when it's ready"), trigger background retry job. |
| Webhook delivery failure | Gupshup retries automatically. Ensure idempotent message processing using message_id deduplication. |

### 7.4 Supabase (PostgreSQL)

| Failure Type | Action |
|---|---|
| Write failure (leads, analytics) | Buffer in Redis. Retry on next request cycle. Log as WARNING. |
| Read failure (agent config) | Serve from Redis cache if available. If cache also empty: send emergency fallback message to customer, log CRITICAL. |
| Connection pool exhausted | Implement retry with jitter (randomised delay 100–500ms). Alert Sentry if persists > 30s. |

### 7.5 Redis (Cache / Session)

| Failure Type | Action |
|---|---|
| Cache unavailable | Bypass cache entirely. Proceed to RAG directly. Log as WARNING (do not escalate to CRITICAL unless sustained). |
| Session memory lost | Treat conversation as new. Agent greets without context. Acceptable degradation — do not expose to customer. |

---

## 8. Hallucination Guard Protocol

This is a mandatory verification step that runs on every AI-generated response before it is sent to the customer.

```
GENERATED RESPONSE → HALLUCINATION CHECK

For each factual claim in the response (price, timing, service name, policy, location):
  1. Find the corresponding chunk(s) from the retrieved knowledge base context
  2. Verify the claim is directly supported by the retrieved text
  3. If NOT supported → REMOVE the claim
  4. If the claim cannot be removed without making the response meaningless → DISCARD response and regenerate from retrieved context only, without LLM synthesis

Prohibited output patterns (auto-flag for removal):
  - Any specific price not present in retrieved chunks
  - Any timing/schedule not present in retrieved chunks
  - Any service or feature name not in the business's knowledge base
  - Any promise or guarantee not explicitly stated in source material
  - Any competitor comparison not explicitly configured by the owner
```

**If hallucination is detected:** Log with `hallucination_detected: true` flag, increment quality monitoring counter, regenerate response. Do not send the hallucinated version under any circumstances.

---

## 9. Personality Compliance Check

Every response must pass this check before delivery:

```
✓ Is the agent name used correctly (not "I" in isolation — "I'm Riya" not just "I")?
✓ Does the emoji level match the configured setting (heavy / moderate / none)?
✓ Is the language correct (English / Hindi / Hinglish as configured)?
✓ Is the greeting time-aware if this is the opening message?
✓ Is the tone within the configured preset (energetic / friendly-professional / formal)?
✓ If outside business hours — is the sleep mode persona active?
✓ Is the response free of robotic, template-like phrasing ("I am an AI assistant...")?
```

If any check fails: rewrite the response with corrected personality overlay. Do not change the factual content — only the presentation.

---

## 10. Intent Escalation Matrix

Every incoming message must be routed correctly. This matrix is the definitive source of truth:

| Intent | Detection Signal | Processing Path | Escalate? |
|---|---|---|---|
| Price inquiry | "fees", "cost", "how much", "price", "charges", "rate" | Cache → RAG Tier 1 | No |
| Availability check | "timing", "open", "batch", "schedule", "hours" | Cache → RAG Tier 1 | No |
| Trial / first visit | "free trial", "visit", "try", "come see", "demo" | RAG Tier 2 + lead capture | No |
| Booking intent | "join", "register", "enroll", "sign up", "admission" | RAG Tier 2 + lead capture | No |
| Competitor comparison | competitor name detected + comparison language | Configured competitor handler | No |
| Complaint / dissatisfaction | "unhappy", "wrong", "bad experience", "cheated" | Human handoff — immediate | YES |
| Emotional / urgent | "urgent", "emergency", "help me", "please" | Human handoff — immediate | YES |
| Out of scope / spam | No business relevance detected | Polite deflection — zero AI cost | No |

---

## 11. Credit & Cost Guardrails

Agents must enforce cost controls at the message level:

- **Before generating any AI response:** check `business.credits_remaining > 0`
  - If credits = 0: send owner notification, send customer a "we'll be with you shortly" message, halt AI processing
- **Before Tier 3 (full GPT-4o):** confirm this is genuinely necessary. Tier 3 costs 3 credits vs 1 for Tier 2. Default to Tier 2 unless the query is explicitly complex, a complaint, or novel.
- **Cache first, always.** A cache hit costs 0 credits and < 1ms. Always attempt cache lookup before any AI call.
- **Daily cap monitoring:** if a business's daily message count exceeds their plan's daily equivalent (monthly credit / 30), send a warning notification to the owner.

---

## 12. Logging & Observability Standards

Every agent action must produce structured logs. Format:

```json
{
  "timestamp": "ISO 8601",
  "task_id": "uuid",
  "business_id": "uuid",
  "agent_id": "uuid",
  "event_type": "message_processed | lead_created | handoff_triggered | fallback_activated | rethink_cycle | error",
  "processing_tier": "0 | 1 | 2 | 3 | fallback",
  "rag_confidence": 0.0,
  "rethink_attempt": 0,
  "credits_consumed": 0.0,
  "response_time_ms": 0,
  "hallucination_detected": false,
  "error_code": null,
  "error_message": null
}
```

**What to log:**
- Every message received and processed
- Every RAG retrieval with confidence score
- Every rethink cycle with reason and outcome
- Every fallback tier activation
- Every external API call result (success/failure/latency)
- Every lead created or updated
- Every handoff triggered
- Every hallucination detected

**What never to log:**
- Raw customer message content
- Customer phone numbers (only hashed values)
- Full conversation transcripts
- Any PII beyond name and masked phone

---

## 13. Agent State Machine

An agent can be in one of the following states. Transitions are explicit and logged.

```
IDLE → PROCESSING → RESPONDING → IDLE
         ↓               ↓
       RETHINKING     HANDING_OFF → WAITING → IDLE (after 30 min or owner intervention)
         ↓
       FALLBACK → RESPONDING → IDLE
         ↓
       ESCALATING → WAITING
```

| State | Description | Max Duration |
|---|---|---|
| IDLE | Ready to receive messages | Indefinite |
| PROCESSING | Handling an incoming message | 8 seconds |
| RETHINKING | Recovery from failure, attempting alternative approach | 15 seconds total |
| RESPONDING | Sending message via Gupshup | 3 seconds |
| HANDING_OFF | Preparing handoff brief and owner notification | 5 seconds |
| WAITING | Human handoff in progress, agent silent | 30 minutes |
| FALLBACK | Serving emergency holding message | 5 seconds |
| ESCALATING | Logging critical error, alerting Sentry | 2 seconds |

If an agent exceeds the Max Duration for any state: force-transition to FALLBACK and log a timeout event.

---

## 14. Deployment & Environment Notes

- **Backend:** Node.js or Python FastAPI (decision required by Week 1 — see PRD Section 13, Q1)
- **Message handler must be idempotent** — Gupshup may deliver webhooks more than once. Use `message_id` deduplication (check Redis before processing: key `processed:{message_id}`, TTL 24h)
- **Pinecone namespaces:** Use `business_id` as namespace. Do not provision separate indexes per business on the free tier (see PRD Section 13, Q2)
- **All secrets** (OpenAI key, Gupshup credentials, Supabase URL, Pinecone key) must be loaded from environment variables — never hardcoded
- **Sentry** must be initialised on startup. Any CRITICAL log must trigger an alert.
- **Graceful shutdown:** on SIGTERM, complete in-flight message processing, flush Redis buffers, close DB connections cleanly

---

## 15. Testing Requirements for Agent Tasks

Before marking any agent pipeline as complete:

1. **Happy path test** — full flow with valid input produces correct, on-brand, factual response
2. **Low-confidence RAG test** — input with no matching knowledge base content triggers correct Tier 3 fallback
3. **Rethink test** — simulate Pinecone timeout → confirm rethink cycle executes → confirm fallback activates if rethink fails
4. **Handoff test** — send a complaint keyword → confirm owner receives WhatsApp notification within 5 seconds → confirm agent enters WAITING state
5. **Hallucination test** — inject a fabricated price into the prompt context → confirm hallucination guard removes it before send
6. **Credits exhausted test** — set credits_remaining = 0 → confirm AI processing halts → confirm owner notification is sent
7. **Idempotency test** — deliver the same webhook payload twice → confirm only one message is processed and sent

---

*End of Agent.md — Version 1.0*
*Prepared for Antigravity Development Team | Project Riya*
