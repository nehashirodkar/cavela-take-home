# Cavela Backend Engineering Take Home Test

## What I built

All four parts of the exercise are done and pushed:

- **Part 1a — NL quote creation** (`POST /api/quotes/`). Free-form supplier text → structured Quote row via Claude's tool-use API.
- **Part 1b — quote recommendation** (`POST /api/quotes/recommend/`). Free-form sourcing brief → up to 3 ranked quote cards with per-pick reasoning. LLM handles semantic match + ranking; rules handle cost math.
- **Part 2a — NL quote editing with propagation** (`POST /api/quotes/<id>/edit/`). Natural-language edits patched to the Quote row, then fanned out as domain events to every linked Order's event stream — atomic, diff-filtered.
- **Part 2b — order history timeline** (`GET /api/orders/<uuid>/history/`). Renders the order's full event stream as a readable UI timeline. Falls out of the event sourcing built for 2a.

Detailed reasoning, tradeoffs, and architectural calls — including decisions I flipped mid-build and a projection bug I hit live — are in [`DECISIONS.md`](./DECISIONS.md). Worth reading in parallel with the code; it's the "why."

## Running it

Prerequisites: Docker + Docker Compose. Anthropic API key in a `.env` at the repo root:

```
ANTHROPIC_API_KEY=sk-ant-...
```

Then:

```bash
docker compose up --build
```

This brings up backend (Django/DRF on :8000), frontend (Vite on :5173), Postgres, Redis, and a Celery worker.

- App: <http://localhost:5173/>
- Browsable API: <http://localhost:8000/api/>
- Django admin: <http://localhost:8000/admin/> — create a superuser first:

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

## Architecture highlights (where to look first)

- **All LLM calls live in [`apps/backend/quotes/llm.py`](./apps/backend/quotes/llm.py)** — three functions, one per flow (extract / patch / recommend), same forced-tool-use pattern across all three. Single, swappable provider boundary.
- **Quotes are a plain Django model. Orders are event-sourced** ([`apps/backend/orders/domain/`](./apps/backend/orders/domain/), [`apps/backend/orders/service_layer/`](./apps/backend/orders/service_layer/)). The event-sourcing call pays off in Parts 2a and 2b — propagation is "append one event per order," and the history timeline is literally a read of the stream.
- **Defense-in-depth against LLM output** is layered: API-enforced schema (tool-use) → view-level whitelist → aggregate-level diff filter. See `EDITABLE_QUOTE_FIELDS` in [`apps/backend/quotes/views.py`](./apps/backend/quotes/views.py) and `_QUOTE_PROPAGATED_FIELDS` in [`apps/backend/orders/domain/model.py`](./apps/backend/orders/domain/model.py).
- **Read models are rebuildable.** Fine-grained projections in [`apps/backend/orders/projections/updaters.py`](./apps/backend/orders/projections/updaters.py), driven from the UoW after events commit. I hit a projection bug mid-build and fixed it by replaying missed events — documented in DECISIONS.md as an accidental demo of CQRS's strength.

---

## Exercise

(Original assignment brief, unchanged below.)

You're provided a working application with basic functionality about quotes and orders. There are two exercises. Requirements are intentionally vague. It's up to you, within the provided definitions, make any decision that enables you moving forward. Cavela team can give you support if needed, but you're encouraged to take and document decisions so you can move on quickly.

You're expected to use LLM-powered tools both for coding and as part of the solutions. You should've been given accounts if needed. If you weren't (sorry about that), ask for them.

There are two exercises to be done. You're expected to return 2 artifacts:

- Git repo that addresses the exercises. It should be runnable and the tests, if any, should pass.
- A document (the format you prefer) explaining the tradeoffs and decisions you took that you think are worth explaining, both in the technical side and in the product side. This should not be "extra work" but a useful thinking and communication tool, write it as you go. Rough notes are fine, don't worry about formatting or anything.

This exercise, with LLM tools, is expected to take about 4 hours, but we're not counting. If you decide to stop without the full exercise, you can send the partial solution and the document.

As you should've been told, you have up to 8 days since you receive the test to give the solution.

Evaluation criteria:

- Despite using LLMs, you must be able to explain the project and the solution. This is not about knowing Django syntax (who cares!) but about code quality, patterns and architecture.
- There's no "target solution". Yours will be used as the basis for the next interview.
- What you deliver will be evaluated as if it was a PR to deploy to production.
- As this is a backend role, we do not expect the frontend implementation to be beautiful but it should be functional.

### First part of the exercise:

1. Create a way to add new quotes only with natural language text input.
    Optional bonus: support for PDF ingestion.
2. Create a way to, given a product name, help the user decide which quote should be picked, which one is the best. _Note: "the best" is obviously subjective, as it depends on different parameters. It's up to you what to do. You won't be qualified with known quotes and expected outcomes but about the overall quality of the proposal._


### Second part of the exercise

1. Add support for editing of quotes with natural language. Quote editing should propagate to orders that were created from that quote.
2. At order detail, show the history of changes of the order. It should start with the creation and list the changes caused by the changes of the related quote.
