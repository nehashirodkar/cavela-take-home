# Decisions & tradeoffs

> Working notes I kept while doing the Cavela take-home. Rough notes on purpose — capturing decisions and reasoning as I went, not polished prose after the fact.

---

## Overall approach

- Time-boxed each part before starting. Kept scope tight on anything that wasn't the architectural focus.
- Used Claude (Anthropic SDK) both for writing code and as the runtime LLM. My own API key, not Cavela's.
- Chose `claude-sonnet-4-5` — balanced quality vs. cost.
- Order of attack: **Part 1a → Part 2a → Part 2b → Part 1b**, so the event-sourcing work (most interesting architecturally) gets full attention. Part 1b gets whatever time is left.

---

## Setup decisions

### Secret management
API key lives in `.env` at repo root (gitignored — I verified `git status` doesn't see it). Injected into the `backend` and `celery` services via `${ANTHROPIC_API_KEY}` in `docker-compose.yml`. Never hardcoded in compose.

I learned a lesson the hard way here: the first time I wrote the compose file, I accidentally put the literal key **inside** the `${...}` placeholder, which Docker Compose parsed as `${VAR-default}` (variable named `sk`, default = the rest of my key). Debugged it by reading the file at the byte level and tracing variable precedence. Fixed and rotated the key. This is why `.env` → compose pointer is the right pattern: no secrets ever in a tracked file.

### Where LLM-calling code lives
New module `apps/backend/quotes/llm.py`. Views don't call the Anthropic SDK directly. Benefits:
- Keeps views thin.
- The LLM boundary is easy to mock in tests.
- If we ever swap providers (OpenAI, self-hosted), one file changes.

---

## Part 1a — NL quote creation

### Endpoint shape
`POST /api/quotes/` with `{"text": "..."}`. Returns the created Quote with full details (`QuoteDetailSerializer`). Frontend uses this to redirect to the quote's detail page.

GET `/api/quotes/` still works (already did) — I just added a `post` method to the existing view, renamed `QuoteListView` → `QuoteListCreateView` to match the orders module's naming.

### Structured output: **tool use (function calling)**
Defined a single tool `record_quote` with a JSON schema mirroring the Quote model's parseable fields. `tool_choice` forces Claude to call that tool — not optionally, mandatorily.

Why tool use over "please return JSON" prompting:
- Schema enforced by the API, not by my parser. Zero retry-on-malformed-JSON logic.
- Cleaner code: schema *is* the spec.
- Industry-standard pattern.

Alternative considered: plain prompt asking for JSON back. Simpler but fragile.

### UX decision: **auto-save as draft, no preview/confirm step**
On successful extraction, save immediately with `status="draft"` and return the Quote. User corrects on the detail page if Claude got something wrong.

Why auto-save:
- The `Quote.status` enum already has `draft` → `ready` → `surfaced`. Using it instead of inventing a new "pending confirmation" state. Respect the existing model.
- Saves a round-trip and halves the UI surface area.
- Assignment mentions drafts implicitly — this interpretation seems intended.

Tradeoff: quote list may get noisier with draft rows. Acceptable — we can filter later.

### Handling missing fields
`supplier_name` and `product_name` are required in the model. If Claude can't identify them confidently, it either still tries (a reasonable guess the user can correct) or we return 400. Most other fields (unit_cost, shipping_cost, etc.) are `null=True, blank=True` in the model — nulls save cleanly.

The prompt explicitly tells Claude "do not guess" for numeric fields. Verified with a sparse test input ("Hey, Acme Widgets can do red widgets. Let me know if interested.") — all numeric fields came back `None`, no hallucination.

### Verified with three input styles
Tested the endpoint with:
1. Formal email from a Mumbai exporter.
2. Casual multi-bullet email from a Vietnamese packaging supplier.
3. Lowercase no-punctuation WhatsApp-style message from a Shenzhen electronics supplier.

All three produced correct Quote rows. The WhatsApp one is a real confidence signal — the prompt is robust to informal text.

### Small frontend additions (not trying to be pretty)
- Textarea + "Create quote" button on the main page, above the quote list.
- Disabled while submitting; shows "Extracting with Claude..." for feedback.
- On success → reload list + navigate to detail page.
- Error shown inline next to the button.
- Also fixed a latent null-pointer bug in the existing quote list render: `Number(q.unit_cost).toFixed(2)` crashes when `unit_cost` is null, which happens with sparse quotes.

Assignment says *"we do not expect the frontend implementation to be beautiful but it should be functional."* Kept the UI minimal on purpose.

---

## Part 1b — quote recommendation
_TBD — doing this last. Plan: a `GET /api/quotes/recommend/?product=...` endpoint. Probably a rules-first approach (cheapest landed cost / MOQ fit / lead time) with the LLM only for a short explanation, if time._

---

## Part 2a — NL editing + order propagation
_TBD. This is the architectural focus._

Initial plan:
- New endpoint `POST /api/quotes/<id>/edit/` with NL text.
- LLM returns a **patch** (only fields to change). Reuse the `record_quote` schema but with all fields optional.
- On apply: save the Quote changes AND emit a domain event `QuoteEditedAppliedEvent` or similar.
- Register an event handler on the orders message bus that, for each order with matching `quote_id`, emits `OrderUpdatedFromQuoteEvent`.
- Add a handler on `Order._apply` to replay that event type.
- Add a projection updater to keep `OrderReadModel` in sync.

Open question I'd want to clarify with product: do we propagate to orders that are already shipped/delivered? Current instinct: propagate regardless; the order's history timeline (Part 2b) shows downstream teams exactly what changed and when.

---

## Part 2b — order history timeline
_TBD — should mostly fall out of the event sourcing already in place. Read `StoredEvent` rows for the aggregate by `aggregate_id`, sorted by `sequence`, serialize with `event_type + occurred_at + event_data`._

---

## Things I cut for scope

- **PDF ingestion bonus** — skipped. Text-only is enough to demonstrate the pattern; PDF extraction is a separate problem domain and would eat a full session.
- **Heavy test coverage** — writing tests only around the Part 2a propagation logic (where regressions are most expensive, and where the architecture is most interesting). Other parts verified by hand via the API and admin.
- **Frontend polish** — intentional. Functional-only.
- **Confidence scores / validation on Claude's output** — the tool-use schema handles types. I rely on `status=draft` + user review as the "validation" step instead of adding confidence thresholds. Worth revisiting in a real production rollout.

---

## Open questions I'd flag to product

1. Should quote edits propagate to orders that are already shipped? Gut says yes, with a clear timeline entry.
2. Should edits trigger a notification to the account owner (email / Slack)? Out of scope here, but the event model makes this easy to add — wire it as another event handler.
3. Does the list view want draft/ready/surfaced filters? Currently all shown, ordered by `-created_at`.
