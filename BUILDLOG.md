# Build Log

## 2026-08-28 — Stage 0: Design and Repository Setup

### Where AI helped

AI was used to translate the official FlyRank capstone brief into a staged implementation checklist and to review the proposed database schema, API surface, quota rules, idempotency strategy, repository structure, and Stripe-compatible fixture approach.

### Decisions I reviewed and own

I chose:

- Python + FastAPI
- PostgreSQL through Docker
- Free and Pro plans
- Free quotas from the official brief
- Pro quotas of 10,000 API calls and 1,000,000 AI tokens per month
- one billable `POST /generate` endpoint
- database-enforced idempotency
- integer money units rather than floats
- a mocked/test Stripe-compatible provider where account access is unavailable
- no live payments

### What was changed or constrained

The design was kept intentionally smaller than a production billing platform. Invoicing, proration, overage billing, and live payment processing were explicitly excluded from the core.

No application code was generated or implemented during Stage 0.

## 2026-08-29 — Stage 1: Application + PostgreSQL Foundation

Implemented the application and persistence foundation for the Usage Metering & Billing Engine.

Completed:

- FastAPI application scaffold and health endpoint
- environment-based settings
- SQLAlchemy database/session layer
- tenant, plan, subscription, usage event, and webhook event models
- PostgreSQL 17 Docker service with persistent volume
- Alembic migration workflow
- tenant-scoped idempotency uniqueness constraint
- usage-event validation constraints and tenant/time index
- deterministic Free and Pro seed data
- stable demo tenant IDs for later acceptance probes
- automatic migration execution during Docker API startup
- clean-volume reconstruction test
- machine-usable run and seed commands in `capstone.yaml`

Verification included migration upgrade/downgrade/re-upgrade, `alembic check`, real PostgreSQL constraint inspection, repeated idempotent seed execution, and a fresh-volume startup.

AI assistance was used for implementation planning, code review, command generation, and verification guidance. Runtime outputs were executed and checked locally before this stage was marked complete.
