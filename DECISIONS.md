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

Ended up flipping my original plan. I'd written "rules-first (cheapest landed cost / MOQ fit / lead time) with LLM only for an explanation." After thinking it through I went with **LLM-first ranking + rules for the numeric math.**

### Why I flipped
- **Rules can't do semantic match.** User types "packaging," catalog says "gift boxes" — any ILIKE filter misses. LLM handles this trivially.
- **Small catalog.** 4 quotes in the demo. Sending the whole table to Claude is cheap and gives it full context for ranking.
- **The LLM IS the demo.** This is an AI-sourcing assignment. Showing Claude read a free-text brief + the catalog and return ranked picks with reasoning is exactly what the product is pitching.
- **Simpler build.** One LLM call, not a two-phase filter-then-explain.

Rules still do the cost math — predictable, auditable numbers (`min_commit_cost`) next to the LLM's qualitative reasoning. Best of both.

### Endpoint shape
`POST /api/quotes/recommend/` with `{"text": "free-form brief"}`. Returns:
```json
{
  "query": "...echoed back for UX context...",
  "recommendations": [
    { "quote": { full Quote data }, "min_commit_cost": 12880.00, "reason": "one sentence" },
    ...
  ]
}
```

POST not GET because briefs are multi-sentence and can contain commas/newlines that URL-encode badly. Also matches the shape of the other LLM-fronted endpoints (`/quotes/`, `/quotes/<id>/edit/`).

### Structured output
Same tool-use idiom as 1a/2a — third variant of the pattern. Tool `recommend_quotes` with schema `{recommendations: [{quote_id, reason}]}`, `maxItems: 3` enforced by the API (Claude literally can't return 4), `tool_choice` forces the call.

System prompt explicitly names the four ranking dimensions (product match, price vs. budget signals, MOQ vs. quantity, lead time vs. timeline) AND tells Claude to return an empty list if nothing plausibly fits — critical to avoid the "LLM feels pressure to produce something" failure mode.

### `min_commit_cost` = `unit_cost × MOQ + shipping_cost`
This is the headline number on each card. It's the smallest dollar amount a buyer would have to commit to take the supplier up on their offer — more meaningful than unit cost alone (ignores MOQ reality) and simpler than "landed cost at your desired quantity" (which would require parsing quantity out of the brief, bigger surface for LLM to get wrong).

Returns `None` defensively if `unit_cost` or `MOQ` is missing. Frontend renders `—` for null, consistent with every other numeric field in the app.

### Defense in depth against the LLM
- `maxItems: 3` schema constraint (API-enforced, not client-checked).
- Hallucinated quote IDs silently skipped rather than raising — one bad pick shouldn't nuke the whole response. So if Claude returns 3 picks and one ID doesn't exist, user sees 2 cards.
- `ExtractionError` → 502 Bad Gateway (not 500), since it's our upstream dependency misbehaving, not our code being broken.

### Live proof this actually works
Tested with brief "I need 1500 branded gift boxes for a product launch mailing — under $2 each". Claude returned an empty list. Initially thought the prompt was too strict, but then I checked the catalog: the relevant supplier (Hanoi Packaging, gift boxes at $0.85) has MOQ = 3000. The user asked for 1500; they literally can't buy from that supplier at their needed quantity without doubling their order. **Claude correctly rejected on MOQ feasibility — exactly what the system prompt told it to do.**

Tested with "Need 800 wireless earbuds, budget around $15 per unit." Got back Shenzhen Electronics at $12.50/unit with reason "Wireless earbuds at $12.50/unit fit within the $15 budget, and the 1,000 MOQ accommodates the 800-unit requirement." Concrete, references the brief's actual numbers, no marketing fluff.

### Frontend
New "Recommend a quote" section at the top of the home page. Placed there on purpose — it's the most prominent LLM-powered feature and the first thing a demo viewer should see.

Three design choices worth noting:
- **Cards, not a table.** Recommendations need vertical room for the "why this fits" sentence; tables are scanning-optimized and compress prose awkwardly.
- **Whole card clickable** → navigates to `/quotes/<id>`. Mirrors the existing row-click pattern on the quotes and orders tables.
- **Empty state is a styled banner**, not a silent "no results." Explicit copy: "No quotes in the catalog fit this brief. Try loosening the constraints, or add a new quote that fits."

### What I didn't build
- **Chat-style refinement.** "Filter those to MOQ < 500." Out of scope; the existing quote edit flow could be adapted if this became a real product need.
- **Sorting/filtering controls on results.** LLM's ranking is the output.
- **Caching.** Every submit = fresh LLM call. Fine for a demo; trivial to cache by `(brief hash, catalog hash)` later.
- **Quantity extraction.** I thought about having Claude parse out the requested quantity and computing `landed_cost_at_quantity = unit × max(quantity, MOQ) + shipping`. Decided against — bigger LLM surface, and `min_commit_cost` already communicates the feasibility floor cleanly.

---

## Part 2a — NL editing + order propagation

This is the architectural focus of the take-home, and where I spent the most time.

### Endpoint shape
`POST /api/quotes/<id>/edit/` with `{"text": "..."}`. Returns:
```json
{
  "quote": { ...updated quote... },
  "changes": { "unit_cost": 5.50, "minimum_order_quantity": 2000 },
  "orders_affected": 2
}
```
`orders_affected` is the fan-out target count — orders linked to the quote — not "orders that actually got a new event." More on that below.

### Structured output: **patch semantics via tool use**
Same tool-use pattern as Part 1a, but a different tool: `apply_quote_edit`. Every field is **optional** (no `required`), and Claude is told to return ONLY the fields the edit actually touches. We pass it the current quote state as JSON so it can do relative edits ("unit cost went up by 10%").

Why patch instead of "return the full quote":
- Smaller blast radius. The LLM can't accidentally clobber a field it wasn't asked to.
- Easier to audit. `changes` in the response IS the diff.
- Makes propagation trivial — the patch dict maps 1:1 to fields on the Order aggregate.

### Defense in depth against the LLM
Even with tool use, Claude can (and did, during testing) echo back unchanged fields. Two layers drop them before anything persists:

1. **View whitelist** (`EDITABLE_QUOTE_FIELDS`) — drops anything that's not one of the seven editable fields. `status`, `id`, timestamps can never be touched this way.
2. **Aggregate diff filter** (`_QUOTE_PROPAGATED_FIELDS` + per-order comparison) — on each Order, only fields whose new value *actually differs from current* produce an `OrderUpdatedFromQuoteEvent`. Unchanged echoes silently drop.

Saw this fire live: one of my test orders was created *after* the quote had already been edited, so a subsequent edit with "unit cost is now $5.50" had nothing new for that order → zero events appended to its stream. The aggregate refused to write a phantom "nothing changed" event. That's the system protecting its own history.

### Propagation architecture — event-driven fan-out
When the view saves the Quote row, it emits `QuoteEditedEvent` onto the orders message bus. From there:

1. Handler `handle_quote_edited` queries `OrderReadModel` for every order with matching `quote_id`.
2. For each order, load the aggregate from its event stream (UoW + repository), replay to current state.
3. Call `order.apply_quote_changes(quote_id, changes)` — which runs the diff filter and appends `OrderUpdatedFromQuoteEvent` if there's something real.
4. UoW commits: writes all new `StoredEvent` rows and runs projections — **all inside one `transaction.atomic()`**. Either every order catches up atomically, or none do.
5. Projection updater `on_order_updated_from_quote` patches `OrderReadModel` rows with the changed fields.

Everything downstream of the quote save is: one call to `orders_messagebus.handle(QuoteEditedEvent(...))`. Clean boundary between the two bounded contexts.

### Why event sourcing on the order side earns its keep here
The Order aggregate was already event-sourced before I started this part. Originally I thought that was overkill for the assignment — but Part 2a is exactly where it pays off:

- **Propagation is just "append one more event per order."** No ad-hoc update-many SQL, no mutable audit table to maintain.
- **Part 2b is basically already done.** Every change to every order is in `StoredEvent`, ordered by `sequence`. Part 2b is just serializing that stream.
- **Read-model rebuilds are free.** When I hit a bug where the projection wasn't running for the new event type (see below), I caught the read model up by replaying the missed events — no migration, no data loss.

### The projection bug I hit (and what it demonstrated)
Mid-build I had the write side fully working — `OrderUpdatedFromQuoteEvent` was being stored correctly — but I'd forgotten to add the new branch to `_run_projections` in the UoW and the corresponding updater function. So the event stream was authoritative and correct, while `OrderReadModel` silently drifted stale.

Caught it by spot-checking the read model vs. the event stream for the same order: stream said 5.50/2000, read model said 3.20/1000. Classic CQRS symptom.

Fix: added the projection branch + updater, then replayed the missed events manually against the affected row (`OrderReadModel.objects.filter(id=oid).update(**event.changes)` in a loop over the stream). Took ~5 minutes. In production this becomes a `./manage.py rebuild_projections` command.

This was an accidental but perfect demonstration of CQRS's selling point: **the write log is the source of truth; read models are disposable caches that can always be recomputed.**

### Frontend
Minimal addition to the existing `QuoteDetail.jsx`:
- Textarea + "Apply edit" button.
- On success, update the quote state in place and show a green banner: "Propagated to N orders" + the `changes` dict inline.
- Errors shown inline (bad input, LLM extraction failure, network).

Same philosophy as Part 1a — functional only, no design.

### Open tradeoff
`orders_affected` is currently "count of linked orders," not "count of orders that actually got a new event." These diverge when the LLM echoes back unchanged values (common). Considered computing the "actually changed" count by counting new `OrderUpdatedFromQuoteEvent` rows from the UoW, but decided the current number is a more useful UX signal — it tells the user how many orders the system *looked at* on their behalf. Worth revisiting if it becomes confusing in practice.

Also leaving the open question from the original plan: **do we propagate to orders that are already shipped/delivered?** Current behavior is propagate regardless; the order history timeline (Part 2b) will show downstream teams exactly what changed and when. In a real product I'd want to confirm this with ops — there's a plausible world where shipped orders should be immutable and edits should branch to a new quote instead.

---

## Part 2b — order history timeline

Basically free, because of the decisions made in Part 2a.

### Endpoint
`GET /api/orders/<uuid>/history/`. Queries `StoredEvent` by `aggregate__aggregate_id`, ordered by `sequence`. Returns a list of `{sequence, event_type, occurred_at, description, payload}` entries. 404 if the aggregate has zero events.

The serializer re-shapes each event for UI rendering rather than passing raw `event_data` through:
- **`sequence` instead of the StoredEvent PK** — the PK leaks the DB's global write order across all aggregates; sequence is the meaningful "Nth event on this order" number.
- **Human-readable `description`** via a type → label map, with fallback to the event class name so new event types don't break the endpoint.
- **`payload` shaped per event type** — OrderCreated shows birth commercial terms, OrderUpdatedFromQuote shows just the changes dict. Different shapes for different events IS the idiomatic event-sourcing approach; the frontend branches on `event_type` to render.

### Frontend
Added a "History" section below the existing detail table on `OrderDetail.jsx`. Each event is an `<li>` with a colored left-border accent (timeline visual cue without pulling in an icon library), the description in bold, seq + timestamp in dim text, and the payload rendered per type (creation summary line, or key → value diff for updates).

Used an independent `useEffect` for the history fetch so a history failure doesn't block the detail view from rendering, and vice versa.

### What I didn't build
- **No clickable order IDs on the home page list.** You navigate by URL directly for now. Trivial to add as a `<Link>`, but it's outside the assignment's core ask.
- **No pagination.** Orders will accumulate events over their lifetime, but realistically "dozens" — not a scaling concern for this use case. Easy to add `?limit=N&offset=M` to the view if needed.
- **No event filtering/search.** Same reasoning — if the stream gets long enough to matter, add it.

### What this validates
The whole point of event sourcing on the order side was the audit trail. This endpoint is the user-facing version of it. Every propagation from Part 2a's quote edits is visible here, with seq numbers proving ordering and timestamps proving when. Someone could walk a supplier through an order's full lifecycle from this one page.

---

## Things I cut for scope

- **PDF ingestion bonus** — skipped. Text-only is enough to demonstrate the pattern; PDF extraction is a separate problem domain and would eat a full session.
- **Heavy test coverage** — 4 focused tests in `apps/backend/orders/tests.py` covering the pieces most likely to silently break: Part 2a propagation (fan-out to every linked order, read model + event log in sync, unrelated orders untouched), the aggregate's no-op diff filter, and the Part 2b history endpoint (shape + 404). Tests dispatch domain events straight onto the message bus — no HTTP, no LLM mocks. The LLM boundary is a single file (`quotes/llm.py`) and adding stubs would mostly test the stubs. The NL extract/patch/recommend flows were verified by hand via the API and admin.
- **Frontend polish** — intentional. Functional-only.
- **Confidence scores / validation on Claude's output** — the tool-use schema handles types. I rely on `status=draft` + user review as the "validation" step instead of adding confidence thresholds. Worth revisiting in a real production rollout.

---

## Open questions I'd flag to product

1. Should quote edits propagate to orders that are already shipped? Gut says yes, with a clear timeline entry.
2. Should edits trigger a notification to the account owner (email / Slack)? Out of scope here, but the event model makes this easy to add — wire it as another event handler.
3. Does the list view want draft/ready/surfaced filters? Currently all shown, ordered by `-created_at`.
