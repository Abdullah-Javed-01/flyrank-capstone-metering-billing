# FlyRank Capstone — Usage Metering & Billing Engine

Backend AI Engineering capstone for the FlyRank Internship.

## Status

Stage 6 — Durable background usage-audit job complete.

## Progress

- Stage 0 — Design and repository setup: complete
- Stage 1 — Application + PostgreSQL foundation: complete
- Stage 2 — Idempotent usage metering: complete
- Stage 3 — Quota enforcement: complete
- Stage 4 — Stripe-compatible checkout + webhooks: complete
- Stage 5 — Cost calculation and monthly rollup: complete
- Stage 6 — Durable background usage-audit job: complete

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

Stage 6 provides the FastAPI/PostgreSQL foundation, tenant-scoped idempotent usage metering, monthly quota enforcement, Stripe-compatible subscription synchronization, integer-based monthly usage-cost rollups, and a durable background usage-audit worker with bounded retries and explicit terminal-failure alerts.

Automated acceptance testing and final capstone packaging remain.


## Pricing

Costs are stored as integer micro-units; floating-point money is not used.

Pinned demo pricing:

| Usage | Cost |
| --- | ---: |
| API call | 100 micro-units / call |
| Fresh input token | 2 micro-units / token |
| Cached input token | 1 micro-unit / token |
| Output token | 8 micro-units / token |
| Reasoning token | 8 micro-units / token |

Reasoning tokens intentionally use the output-token rate. Cached input is intentionally cheaper than fresh input.

`GET /usage` returns the current UTC month's aggregate `cost_micro_units`.

## Background Usage Audit

The API and background worker run as separate Docker services.

`POST /jobs/usage-audit`

- creates a durable PostgreSQL job
- returns without waiting for the slow audit
- supports a development-only failure simulation for retry evidence

`GET /jobs/usage-audit/{job_id}`

- returns the tenant-scoped job status and result

The worker claims jobs with PostgreSQL row locking, performs the slow audit independently of the request path, and persists job state.

Retry policy:

- maximum attempts: 3
- retries use bounded exponential backoff
- exhausted failures become `failed`
- terminal failures emit an explicit `ALERT usage_audit_failed` log

The usage-audit worker does not control quota correctness. Source `usage_events` remain the billing and quota source of truth.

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
