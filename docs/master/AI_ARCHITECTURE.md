# Clinic receptionist architecture

**Proposed decision.** Keep a small LangGraph workflow while the team can reuse typed routing, tests and adapters. Use one optional language model for difficult intent and entity extraction. The application resolves identity, facts, appointment changes and human contact. Direct search, booking, cancellation, rescheduling, history and support must run with no model key and no graph initialized. The [current audit](REPOSITORY_AUDIT.md) A17–29 identifies the behavior to preserve.

## Capability placement

| Request or role | Executor and reason | Boundaries and phase |
|---|---|---|
| Supervisor | Deterministic policy dispatcher. LangGraph is an adapter over typed transitions. | Phase 9. One route per turn following safety, scope and confirmation checks. No autonomous retry loops. |
| Intent classification | Local explicit actions, dictionaries and parsers first. Optional Gemini schema extraction for uncertain language. | Phase 9. Validate all evidence against user text or selected UI objects. Clarify on conflict. |
| Doctor search | Directory query by approved name, alias, specialty and geographic filters. | Phase 5 public data only. Phase 9 can parse filters. Show disambiguation before selecting. |
| Clinic discovery | Public listing service with active publication and verified location filters. | Phase 5. Cross-clinic exploration uses public search outside any private clinic context. |
| Recommendation | Deterministic ranking based on requested price, location and earliest verified appointment. | Phase 5 baseline. Later personalization needs permission and a measured improvement. Explain ordering without medical suitability claims. |
| Availability | Phase 6 scheduling query with assignment, calendar, exceptions and global busy filtering. | Return timestamped real slots only. Never reveal the other clinic or reason for a busy interval. |
| Booking | Phase 6 appointment command reused by direct and confirmed conversational paths. | Phase 9 proposes an exact visit. Price or policy change forces review. |
| Cancellation | Same scheduling service checks current ownership, deadline and applicable fee. | Distinct from stopping the conversation or declining a proposal. |
| Rescheduling | Same service atomically moves one owned appointment into an explicitly selected destination. | No two independent calls. Failure preserves original booking. Cross-clinic moves require separate explicit workflows. |
| FAQ and RAG | Scoped approved answers with lexical search and optional semantic reranking. | Phase 9. Display verbatim approved language with a source. No generated clinical advice. |
| Human escalation | Direct support service with rules for explicit requests, complaints and safety boundaries. | Phase 8 queue, phase 9 orchestration. Always available independently of the provider. |
| Reminders | Outbox worker schedules approved message templates with preference checks. | Phase 10. Ignore stale appointment versions and duplicate events. |
| Waiting list | Eligibility and priority policy in scheduling, notification worker delivers expiring offers. | Phase 10. A delivered offer never confirms a booking. |
| Analytics assistant | Phase 12 approved aggregate views first. Optional phase 13 phrasing to an allowlisted report ID. | Staff context only. Enforce permissions and small-cell suppression. No arbitrary SQL or identifiable row output. |
| Feedback collection | Completion event requests structured feedback once per eligible visit. | After MVP. Optional later classification of de-identified complaints routes to moderators. Never publish synthesized patient reviews. |

A separate agent per intent would add handoffs, model calls, ambiguous tool ownership and repeated context. A plain state machine remains a fallback if graph persistence or dependency costs exceed the measured benefit. No second provider receives data automatically.

## One turn

```mermaid
flowchart TD
  U["Message or explicit UI event"] --> S["Authenticate and bind conversation scope"]
  S --> X{"Current authorized scope?"}
  X -->|no| D["Deny or start clean conversation"]
  X -->|yes| G{"Safety, stop or handoff?"}
  G -->|yes| H["Invalidate proposal and apply approved response or ticket policy"]
  G -->|no| P{"Active proposal?"}
  P -->|yes| A{"Exact, bound decision?"}
  A -->|confirm| T["Recheck and execute shared command"]
  A -->|decline| N["Discard proposal only"]
  A -->|unclear| Y["Ask to confirm, decline or edit"]
  P -->|no| I["Local parse, optional structured extraction"]
  I --> F{"Validated intent and evidence?"}
  F -->|no| Q["Ask one focused question or offer staff"]
  F -->|read| R["Scoped facts from directory, calendar or knowledge"]
  F -->|change| V["Validate current selection and build proposal"]
  R --> W["Localized deterministic response"]
  V --> W
  T --> W
  B["Manual visit review"] --> T
```

1. **Resolve context.** The server authenticates the actor and resolves patient subject, active clinic, selected authorized branch and locale. Use authenticated self only for the initial booking release. Resolve family authority anew if that capability is enabled. Require a published clinic for its receptionist. Show guest public search with no private context. Never accept a model-supplied principal, tenant or delegated scope.
2. **Serialize one conversation.** Deduplicate by conversation and client turn key. In a short transaction check expiry, current version and sequence. Use a short lease or compare-and-swap and one outstanding turn per conversation. Release database resources before model I/O. Recheck the same authorization, version and active policy before persisting results. Ignore stale replies and duplicate completions. No process-wide lock.
3. **Interrupt safely.** High-confidence urgent wording takes priority over every confirmation. Show medically reviewed static local emergency guidance without delay or promises of monitoring. Do not diagnose, triage, prescribe or decide a treatment path. General medical requests receive a fixed boundary response and access to qualified help. A human request or complaint bypasses classification, invalidates pending changes and creates a scoped support request where permitted. Use a direct visible support button even if the text detector misses colloquial language.
4. **Resolve the pending choice.** An exact affirmative with no current displayed action never changes anything. A negative discards the matching proposal. Mixed text is not consent. An explicit edit invalidates the old version, then collects changed fields. A new unrelated operation requires discarding the old proposal before another can become active. Stop ends the draft and invalidates the proposal without cancelling confirmed visits.
5. **Determine intent.** Validate any UI selection against server-held options or use an explicit deterministic parse. Otherwise send a minimal sanitized excerpt for one structured extraction. Constrain intent to search, availability, FAQ, book, cancel visit, move, human, stop, medical boundary or clarify. Reject multiple incompatible operations and groundedness failures. Return a question or manual link on malformed or unavailable extraction. The model cannot approve a prior request.
6. **Resolve facts.** Check approved catalog values and availability in the active context. Produce response blocks using approved templates. Provide a path into the direct flow with the selected public reference, requiring revalidation. Never stream tentative prices, slot assertions, tickets or completion text. Save only the rendered message and allowed structured progress.
7. **Finalize.** Persist neither raw provider traces nor private model reasoning. Record operation results, usage and redacted reason codes separately. A failed transcript write cannot justify replaying a booking. Let the patient retrieve the committed visit via history or operation status.

## Internal contracts and confirmation

The following are logical service calls inside the monolith. Public API ownership stays in [API design](API_DESIGN.md). No model call gets database access, generic HTTP, a payment tool, an arbitrary code tool, an outbound message tool or session credentials.

| Call | Input shape and validation | Result exposed to the renderer |
|---|---|---|
| Extract intent | Bounded sanitized text, language hint and unfilled field names. Output enum plus spans for name, area, specialty, day, time, price preference, selection ordinal and ambiguity flags. Strict types, no extra properties, finite ranges and length bounds. | Candidate fields only. Where text changed during redaction validate spans against the exact sanitized input. Reject unknown terms and ungrounded assumptions. |
| Find public options | Allowlisted normalized filters, approved service category, sort and bounded cursor. A conversational clinic query always intersects the current clinic. | Ordered candidate handles mapping to server-held references. Patient sees verified name, branch, service and price basis. |
| List visit options | Selected active assignment and service, unambiguous calendar day in branch timezone and bounded date range. | Current slot handles, local times, observation time, effective amount in EGP minor units, price version and policy summary. No synthetic alternatives. |
| Resolve my visit | Authenticated subject and active scope plus a handle previously shown to that subject. | Minimal visit summary, status, version and authorized changes. If multiple visits match, request explicit selection. |
| Retrieve approved answer | Sanitized administrative question plus server-selected corpus version, branch, audience and locale. | Approved answer, evidence ID and revision or a reasoned no-answer code. |
| Stage action | **Application only.** Actor, subject, clinic, branch, conversation revision, selected doctor, service, exact slot or current appointment and version, operation, quote and policy versions. | Displayable review, server-generated action ID, revision and expiry. The model can suggest arguments with evidence but cannot create or execute the action itself. |
| Decide action | **Application only.** Authenticated actor, displayed action reference and version, explicit decision, conversation revision and stable idempotency key. No replacement payload allowed. | Committed receipt and current status, decline, expiry, stale selection, conflict, forbidden or outcome pending reconciliation. |
| Request staff | **Application only.** Approved queue, minimal category, permitted contact preference and deduplication key. | Persisted ticket reference and state or explicit failure and approved fallback contact. |

**State invariants.** One actionable proposal per conversation. It expires at the earliest of five minutes, session expiry, authority loss, quote expiry or associated hold expiry. Display clinic, branch, doctor, visit type, subject, full local date/time, currency, total and consequences of changing or cancelling. For a move display both times. A proposal alone reserves nothing. If the booking service explicitly issues a hold, show the actual remaining duration and release it on discard or expiry.

A button sends the action reference and revision. For compatibility, a standalone normalized `YES`, `نعم` or `أيوه`, or `NO` or `لا`, is accepted only when the client binds the last displayed current proposal and no intervening edit, switch or replacement occurred. A delayed affirmative from a prior session must fail. For channels without reliable reply binding, require an authenticated review link. The final transaction validates scope, active authority, versions, terms, availability and idempotency. It commits the action outcome, appointment history, audit and outbox atomically or rolls back. Same key and payload returns the existing outcome. Same key with different payload conflicts. A failed move leaves the original authoritative. If the response is lost, show “Checking your appointment” until status is read back. A model sentence, generated code or provider timeout never establishes success.

## Isolation, memory and localization

Use the [relational model](DATABASE_DESIGN.md). `conversations` is clinic-bound with optional branch before selection. A private exchange belongs to one user and applicable patient. `messages` is the visible history. Use a server-issued opaque identifier for context, never a user-supplied thread hash as authority. Reconstruct minimal state from authorized history and typed progress. A retained checkpoint must have the same access checks, deletion entries and expiry as the transcript. Clear transient context on logout or revocation. Proposed inactivity limit is 30 minutes for resuming a draft, independent of login lifetime. Close inactive drafts and allow reading retained history without restoring executable choices. Apply a 30-day maximum after closure to chat and derived state subject to approved retention and documented holds.

Scope changes are explicit. On changing clinic, invalidate pending actions, release owned transient holds, close the old assistant context, clear server/client candidate lists and open a new scoped conversation. Preserve previous history only under its original access policy. Reject late responses by version. On changing branch, subject or actor repeat context isolation. A language change alone keeps resolved IDs and expiry, re-rendering the same proposal without auto-confirmation. Never transfer conversation details from one clinic to another to simplify search.

| Input examples | Required resolution |
|---|---|
| `عايز أحجز بكرة بعد العصر` | Resolve tomorrow in branch time. Treat “after the afternoon” as a preference, ask for missing service or branch, then show a small set of actual options. |
| `أريد تعديل موعدي يوم الخميس` | Ask which existing visit and which Thursday if ambiguous. Show both full dates before proposing a move. |
| `د. محمد علي في Nasr City next Monday ٦ pm` | Normalize Arabic digits and script variants, use bilingual approved aliases and locality. Disambiguate two matching doctor IDs with specialty and branch even when names are identical. |
| `بكرة الساعة ٧` | Clarify AM/PM. Resolve relative dates once using an injected server clock and IANA branch timezone, initially Africa/Cairo. Reconfirm after date rollover. Reject nonexistent times and disambiguate repeated wall times. |
| `cancel` or `خلاص مش عايز` | Distinguish stopping chat from cancelling a real appointment. If ambiguous, ask which action was intended. A declined proposal never cancels an existing visit. |
| `Yes, but at 8 instead` or `أيوه بس غير الفرع` | No confirmation. Invalidate superseded proposals, re-resolve the corrected fields and show a fresh review. |
| `محتاج أكلم حد من الاستقبال` | Bypass model and pending confirmation. Offer an authorized human path even during an outage. |

Normalize diacritics, punctuation, tatweel, Arabic and Persian digits and common spelling variants for matching only. Preserve stored display text. Prefer explicit language setting, use the latest message as a hint when unset and keep proper names intact. Follow [localization policy](LOCALIZATION_PLAN.md) for mixed-script rendering. Never infer gender, insurance, diagnosis or medical suitability from names or text. Persist field provenance and selection revision. If an answer is ambiguous, ask for the single missing fact with greatest impact on available choices.

## Knowledge publication and grounded answers

1. Authorized clinic editors draft versioned `receptionist_configs` and `knowledge_documents`. Approved controls include languages, greeting templates, opening and support hours, approved contacts, queue assignment, enabled services, permitted channels and spend ceilings. Branch-specific settings override only explicitly authorized fields. No arbitrary prompt code, model choice, secrets, permission grants or external tool URLs in tenant content.
2. Validate permitted formats, file size, scan result, language, scope, owner, source, review and expiry information. Reject personal data, hidden instructions, unsafe links, duplicate identifiers, contradictory effective versions and clinical treatment advice. Review extracted text separately from original attachments. A clinic approver records reviewer, reason and version. Publication audit and rollback are mandatory.
3. Build `knowledge_chunks` offline. Begin with scoped lexical search. Enable embeddings and PostgreSQL vector retrieval only after measured gains on a held-out dialect set, model/privacy approval and an isolation test. Version embedding model, dimensions, chunker and content digest. Check finite vectors and shape. Never mix models in one retrieval. Stage a complete new version, run evaluation, then switch `knowledge_bases.active_revision` atomically. Keep prior approved version rollback-ready unless withdrawn.
4. Authenticate before retrieval. Restrict by clinic, authorized branch or explicitly shared clinic-wide content, audience, locale, publication state, time and active revision **before** scoring. Rank only eligible candidates. Recheck evidence before response. Cache approved static answers by full scope, language, normalized nonpersonal intent and revision. No raw question or patient data in shared cache keys. Purge immediately on withdrawal. No stale fallback after expiry.
5. Require an approved exact source or sufficiently strong evidence with adequate margin over conflicting answers. Tune score and margin per locale and model on calibration data. Missing, conflicting, low-confidence, unavailable or stale evidence returns a truthful no-answer and offers staff. Show the approved answer in its supported language and a safe source label. Never display private document URLs. No answer generation from arbitrary retrieved paragraphs.
6. Live operational facts always use authoritative records. Appointment inventory comes from scheduling, prices from effective quotes, service availability from active assignments, branch addresses and public numbers from the approved directory, policy terms from the currently approved policy. An FAQ cannot override a current fact. Suppress contradictory answers, route for correction and let an owner withdraw the source immediately.

## Provider, safety and failure controls

**Integration contract.** Adapt `utils/llms.py` behind typed extract and embed ports. Return result, normalized provider error, provider/model version, usage counters and elapsed time. Separate chat and embedding consent, keys, breakers and health. Choose a provider and version only after synthetic evaluation and contractual, retention, residency and data-use review. Pin prompt, schema, language pack and safety versions. Log identifiers and reason codes without patient text. No automatic failover to an unapproved model.

Use server-built schemas with explicit tool allowlists. Gemini [function calling](https://ai.google.dev/gemini-api/docs/function-calling) supplies candidate arguments. The application authorizes calls and constructs every patient-visible operational claim. Treat model output, documents, names, conversation history and inbound channel content as untrusted data. Separate instructions from content and reject arbitrary tool requests. Limit forwarded text to necessary redacted excerpts. Remove account IDs, credentials, phone numbers, emails and identifying details before generation **and** embedding. Resolve publicly listed doctor names locally where possible. If safe minimization or valid consent is unavailable, use the direct or local-only path. Never send transcript dumps, medical narratives, uploaded documents or reset tokens. Apply the same restrictions to traces, provider debugging, analytics and evaluation sampling. This design follows the risk boundaries in OWASP guidance on [prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) and [excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).

**Initial engineering budgets, subject to measurement.** One extraction and at most one query embedding per ordinary turn, zero generation for direct actions, exact decisions and explicit support. Limit the model to a sanitized current excerpt, up to two relevant preceding fragments, 1,500 input and 200 output tokens per extraction. Keep a five-second end-to-end turn deadline with a shorter provider deadline and no automatic generation retry on the interactive path. Open the affected circuit after five consecutive transient failures for 30 seconds, then allow one controlled probe. Bound concurrency separately from the booking process. Apply clinic and platform quotas before provider calls. Meter each attempt in `ai_usage`, including rejected or failed attempts where billed. Reconcile provider invoices against recorded input, output, embedding units, retries, region and rate version. The [cost model](COST_ESTIMATION.md) uses a planning assumption of USD 0.012 per assisted conversation, sensitivity USD 0.003–0.05.

| Failure | Required behavior |
|---|---|
| Provider timeout, throttling, missing key or quota exhausted | Stop model calls. Keep support, appointment status, pending decisions and direct booking available. Display one localized fallback and a direct action. |
| No eligible corpus, index mismatch or retired version | No inferred facts. Use independently authorized exact approved content if available. Otherwise escalate or provide verified contact. |
| Staff request, complaint or repeated failed clarification | Invalidate proposal, create one `support_tickets` record with minimal permitted context, acknowledge persistence with case ID and mark conversation handed off. Do not imply a person is connected. |
| Notification failure | Keep the pending ticket visible to the correct staff queue. Retry via outbox, alert overdue cases and deduplicate delivery. |
| Ticket write fails | No ticket number or queue promise. Give the approved fallback contact if available and preserve access to manual actions. |
| Staff takes over | Record assignment, acknowledgment and resolution or permitted cancellation. Disable automated proposals until explicit handback into a fresh context. Staff use their own booking permissions and confirmation policy. |
| Confirmed booking but connection lost | Resolve original key against the committed receipt. Recheck appointment visibility and return authorized current status. Never create another visit to repair a missing reply. |

## Delivery gates

Phase 6 proves booking parity without AI. Phase 8 proves staffed escalation and failure disclosure. Phase 9 runs the [evaluation plan](AI_EVALUATION_PLAN.md) for each provider and approved corpus. Start with an isolated synthetic replay, then a consented limited clinic pilot. Enable read-only assistance ahead of proposals. A clinic or global kill switch disables new model requests and invalidates unconfirmed proposals without altering confirmed appointments. Restore previous approved config only after rerunning failed cases. Phase 10 adds background reminders and offers via deterministic workers. New voice or messaging channels must independently meet identity, consent, replay and explicit-confirmation gates.
