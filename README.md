# FlyRank Capstone — Usage Metering & Billing Engine

Backend AI Engineering capstone for the FlyRank Internship.

## Status

Stage 4 — Stripe-compatible checkout + webhooks complete.

## Progress

- Stage 0 — Design and repository setup: complete
- Stage 1 — Application + PostgreSQL foundation: complete
- Stage 2 — Idempotent usage metering: complete
- Stage 3 — Quota enforcement: complete
- Stage 4 — Stripe-compatible checkout + webhooks: complete

## Goal

Build a multi-tenant backend that can:

- meter usage safely under retries
- enforce monthly plan quotas
- calculate usage costs using integer money units
- synchronize subscriptions through a Stripe-compatible test/mock flow
- isolate usage and subscription data by tenant

## Core Scope

The intentionally small core contains:

- 2 plans: Free and Pro
- 2 usage types: API calls and AI tokens
- 1 dummy billable endpoint
- PostgreSQL persistence
- Python + FastAPI
- Docker
- Stripe-style subscription and webhook behavior using approved test/mock fixtures where necessary

The detailed Stage 0 design is documented in `DESIGN.md`.

## Current Limitations

Stage 4 provides the FastAPI/PostgreSQL foundation, tenant-scoped idempotent usage metering, monthly quota enforcement, tenant usage summaries, and a Stripe-compatible mocked/test checkout and signed-webhook subscription flow.

Pricing and background-job work remain for later stages.


## Local Run

Start PostgreSQL and the FastAPI service:

```bash
docker compose up --build -d
```

The API container automatically applies Alembic migrations before starting Uvicorn.

Seed deterministic Free and Pro demo tenants:

```bash
docker compose exec api python -m scripts.seed
```

Demo tenants:

- Free: `11111111-1111-1111-1111-111111111111`
- Pro: `22222222-2222-2222-2222-222222222222`

Health check:

```text
GET http://localhost:8000/health
```

The seed command is idempotent and can be run repeatedly without duplicating plans, tenants, or subscriptions.
