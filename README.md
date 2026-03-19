# Cavela Backend Engineering Take Home Test

## Setup

Running

    docker compose up --build

Create a Django admin superuser

    docker compose exec backend python manage.py migrate
    docker compose exec backend python manage.py createsuperuser

Browser hits Vite at localhost:5173. Vite proxies /api/* to http://backend:8000 (Docker internal network).

Django admin: http://localhost:8000/admin

## Exercise

You're provided a working application with basic functionality about quotes and orders. You'll be asked to do two things. Requirements are intentionally vague. It's up to you, within the provided definitions, make any decision that enables you moving forward. Cavela team can give you support if needed, but you're encouraged to take and document decisions and move on quickly.

You're expected to use LLM-powered tools both for coding and to solve the solutions. You should've been given accounts if needed. If you weren't (sorry about that), ask for them.

There are two exercises to be done. You're expected to return 2 artifacts:

- Git repo that addresses the 2 parts of the exercise. It should be runnable and the tests, if any, should pass.
- A document (the format you prefer) explaining the tradeoffs and decisions you took that you think are worth explaining, both in the technical side and in the product side.

### First part of the exercise:

Create a way to add new quotes and edit existing ones with natural language.

Optional bonus: support for PDF ingestion.