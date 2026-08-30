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

## 2026-08-29 - Stage 2: Idempotent Usage Metering

Implemented the core billable endpoint and retry-safe usage persistence.

Completed:

- `POST /generate`
- tenant identification through `X-Tenant-ID`
- idempotency through `Idempotency-Key`
- validated `api_call` and `ai_tokens` request schemas
- deterministic SHA-256 request fingerprints
- stored response replay for duplicate requests
- 409 conflict when an idempotency key is reused with a different body
- PostgreSQL-backed usage events
- tenant-scoped idempotency lookup
- database unique constraint as the final concurrency safeguard
- `IntegrityError` recovery for concurrent duplicate inserts
- API call quantity metering
- separate AI token field persistence
- tenant isolation verification

Runtime verification proved that identical retries return identical responses and create exactly one database row. Conflicting retries return 409 without changing the stored usage event. The same key can safely be used by separate tenants.

AI assistance was used for implementation planning, code review, command generation, and verification guidance. All runtime probes were executed locally against the real Docker/PostgreSQL stack.
## 2026-08-30 - Stage 3: Monthly Quota Enforcement

Implemented tenant plan lookup, current-month usage aggregation, quota enforcement, and `GET /usage`.

Completed:

- UTC calendar-month usage windows
- active subscription and plan lookup
- API call monthly quota enforcement
- AI token monthly quota enforcement
- exact-limit requests are allowed
- requests beyond the limit return HTTP 429
- rejected requests create no usage events
- `GET /usage` reports plan, usage, limits, and remaining quota
- PostgreSQL tenant row locking with `FOR UPDATE`
- idempotency re-check after acquiring the tenant lock
- quota check and usage insertion in the same transaction
- Free API call boundary verified at 1,000/month
- Free AI token boundary verified at 100,000/month

Runtime verification was executed against the real Docker/PostgreSQL stack.

AI assistance was used for implementation planning, code review, command generation, and verification guidance.

## 2026-08-30 - Stage 4: Stripe-Compatible Checkout + Webhooks

Implemented the FlyRank-approved mocked/test Stripe-compatible subscription flow.

Completed:

- `POST /billing/checkout`
- deterministic mock Stripe-compatible Pro price configuration
- checkout sessions do not directly modify subscription state
- `POST /webhooks/stripe`
- Stripe-style `Stripe-Signature` HMAC-SHA256 verification
- webhook timestamp tolerance checking
- `checkout.session.completed`
- `customer.subscription.updated`
- `customer.subscription.deleted`
- subscription customer/subscription ID synchronization
- subscription period synchronization
- Free-to-Pro upgrade driven only by a verified webhook
- webhook event replay protection using the existing `stripe_webhook_events` table
- database-backed duplicate event detection
- transactional webhook state updates
- forged signatures rejected before database mutation

Acceptance verification proved:

- valid signed checkout webhook upgraded the seeded Free tenant to Pro
- `GET /usage` immediately reflected Pro limits of 10,000 API calls and 1,000,000 AI tokens
- replaying the same webhook event ID returned `duplicate=true`
- PostgreSQL contained exactly one row for the replayed event ID
- a current-timestamp forged HMAC returned HTTP 400
- the forged event created zero webhook rows and made no subscription change
- `customer.subscription.updated` preserved the Pro plan and synchronized customer, subscription, and UTC period fields
- `customer.subscription.deleted` synchronized the subscription to Free / canceled
- all three required webhook event types were persisted exactly once

The mocked/test flow is intentional because live Stripe access is unavailable for this project and the approved fixture path preserves the required checkout, signature-verification, replay-deduplication, and subscription-sync semantics.

AI assistance was used for implementation planning, code review, fixture generation, command generation, and verification guidance. All acceptance probes were executed locally against the real FastAPI/PostgreSQL Docker stack.

## 2026-08-30 - Stage 5: Cost Calculation and Monthly Rollup

Implemented integer-based usage pricing and monthly cost aggregation.

Completed:

- pinned pricing constants in environment-driven configuration
- API-call cost calculation
- separate fresh-input token pricing
- cheaper cached-input token pricing
- output-token pricing
- reasoning tokens priced directly with the output-token rate
- per-event `cost_micro_units` persistence
- current UTC-month cost aggregation
- `GET /usage` monthly `cost_micro_units` output
- pricing validation that cached input must remain cheaper than fresh input
- idempotent retries preserve the original event and do not double-charge

Pinned demo rates:

- API call: 100 micro-units per call
- fresh input token: 2 micro-units per token
- cached input token: 1 micro-unit per token
- output token: 8 micro-units per token
- reasoning token: output rate, 8 micro-units per token

Acceptance verification used five independent usage events:

- one API call = 100 micro-units
- 100 fresh input tokens = 200 micro-units
- 100 cached input tokens = 100 micro-units
- 100 output tokens = 800 micro-units
- 100 reasoning tokens = 800 micro-units

The exact total was 2,000 micro-units. PostgreSQL and `GET /usage` independently reported the same total.

Replaying the reasoning-token request with the same idempotency key returned the original event and left both the event count and monthly cost unchanged.

AI assistance was used for implementation planning, code review, deterministic pricing selection, command generation, and verification guidance. Runtime acceptance probes were executed locally against the real FastAPI/PostgreSQL Docker stack.

## 2026-08-30 - Stage 6: Durable Background Usage Audit

Implemented the required background-job pattern using PostgreSQL as a durable queue and a separate Docker worker process.

Completed:

- persistent `usage_audit_jobs` table and Alembic migration
- tenant-scoped enqueue and status endpoints
- separate `worker` Docker service
- PostgreSQL `FOR UPDATE SKIP LOCKED` job claiming
- slow usage-audit processing outside the HTTP request path
- maximum of 3 attempts
- bounded exponential retry delays
- persistent success and failure state
- explicit terminal `ALERT usage_audit_failed` logging
- development-only deterministic failure simulation
- quota and billing source-of-truth behavior left unchanged

Successful runtime proof:

- enqueue returned in 55 ms
- initial state was `pending`, attempts `0`
- worker processed the audit independently
- final status was `done`
- attempts were `1`
- persisted audit result reported 1 API call, 400 AI tokens, and 2,000 cost micro-units
- worker log recorded `usage_audit_started` and `usage_audit_completed`

Bounded failure proof:

- enqueue returned in 52 ms
- initial state was `pending`, attempts `0`, max attempts `3`
- attempt 1 failed and scheduled a retry
- attempt 2 failed and scheduled a retry
- attempt 3 failed terminally
- final state was `failed`
- persisted attempts remained exactly `3`
- final error was `Simulated usage-audit failure for retry proof.`
- worker emitted `ALERT usage_audit_failed`

Direct PostgreSQL proof:

`failed|3|3|t|Simulated usage-audit failure for retry proof.|t`

Successful PostgreSQL proof:

`done|1|3|2000|t`

Normal `/health` and `/usage` behavior remained correct after the failing background job.

AI assistance was used for architecture planning, implementation guidance, migration review, runtime-probe generation, and evidence review. Acceptance probes were executed locally against the actual Dockerized FastAPI, PostgreSQL, and worker stack.

## 2026-08-30 - Stage 7: Final Evaluation and Submission Packaging

### Where AI helped

AI was used to translate the published evaluator probes into deterministic PowerShell acceptance commands, review their runtime output, identify which final documentation fields were still missing, and draft the final evidence summary.

### What I verified myself

I executed every final evaluator probe locally against a newly rebuilt Docker stack and inspected both API responses and PostgreSQL state.

Fresh-stack verification confirmed:

- the project boots from an empty Docker volume
- migrations reach the current Alembic head
- Alembic reports no schema drift
- the documented seed command works
- health returns HTTP 200

Published evaluator probes all passed:

1. retrying one billable request produced one event and the exact original response
2. the exact Free-token quota boundary was accepted and the next token returned 429 without persistence
3. checkout alone did not alter plan state; a verified webhook upgraded Free to Pro and immediately changed quotas
4. a forged webhook returned 400 with no mutation; replaying a valid event was deduplicated
5. pinned cached-input and reasoning-token pricing produced the exact expected 2,000 micro-unit total

### Corrections made during finalization

The earlier `capstone.yaml` contained an unfinished test placeholder. The official brief states that the test command is optional, so the placeholder was removed instead of inventing a test command.

The README was expanded with an explicit architecture diagram and an honest limitations section because both are required in the submission package.

A full automated test suite was deliberately not added because the official brief marks it as optional/stretch work. Runtime evaluator probes were prioritized instead.

No new product features or stretch goals were added during finalization.
