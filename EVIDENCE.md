# Evidence

FlyRank Backend AI Capstone — Usage Metering & Billing Engine

Evidence will be added only after a requirement has been executed and verified. No behavioral requirement is claimed complete during Stage 0.

## Stage 0 — Design Gate

Design document:

`DESIGN.md`

The design covers:

- tenants, plans, subscriptions, and usage events
- Free and Pro quotas
- metering API contract
- database-backed idempotency strategy
- quota boundary rule
- integer money representation
- tenant isolation
- Stripe-compatible test/mock webhook strategy

The Git commit containing the design document is the proof for the Stage 0 design gate.

## Section 6 Requirements

Real command output, HTTP transcripts, tests, and logs will be pasted here as each later requirement is actually verified.

## Stage 1 — Application + PostgreSQL Foundation

Status: complete.

### FastAPI foundation

- FastAPI application starts successfully.
- `GET /health` returns HTTP 200 with `{"status":"ok"}`.
- Swagger/OpenAPI loads successfully.
- Configuration is environment-driven.
- `.env` is not committed.

### PostgreSQL schema

Real PostgreSQL 17 persistence is used through Docker Compose.

Alembic migration:

`4b5e004d5e09_create_billing_foundation_tables.py`

Business tables created:

- `plans`
- `tenants`
- `subscriptions`
- `usage_events`
- `stripe_webhook_events`

Alembic additionally maintains its own `alembic_version` table.

Verified database constraints on `usage_events`:

- `pk_usage_events`
- `fk_usage_events_tenant_id_tenants`
- `uq_usage_events_tenant_idempotency_key`
- `ck_usage_events_usage_type`
- `ck_usage_events_nonnegative_usage`

Verified index:

- `ix_usage_events_tenant_created_at`

Alembic downgrade to base and re-upgrade to head both completed successfully.

`alembic check` reported:

`No new upgrade operations detected.`

### Deterministic seed

Free plan:

- API calls/month: 1,000
- AI tokens/month: 100,000

Pro plan:

- API calls/month: 10,000
- AI tokens/month: 1,000,000

Stable demo tenants:

- Free tenant: `11111111-1111-1111-1111-111111111111`
- Pro tenant: `22222222-2222-2222-2222-222222222222`

Running the seed command twice produced exactly:

- plans: 2
- tenants: 2
- subscriptions: 2
- usage events: 0

This proves the seed is idempotent.

### Clean-volume verification

A clean database reconstruction was tested with:

```bash
docker compose down -v
docker compose up --build -d
```

On the fresh volume:

1. PostgreSQL became healthy.
2. The API container automatically ran `alembic upgrade head`.
3. Revision `4b5e004d5e09` created the complete schema.
4. Uvicorn started successfully.
5. `GET /health` returned 200.
6. The documented seed command populated the deterministic demo data.

No manual migration command was required.
