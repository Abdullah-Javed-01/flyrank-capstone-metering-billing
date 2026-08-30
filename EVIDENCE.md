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

## Stage 2 - Idempotent Usage Metering

Status: complete.

### Billable endpoint

`POST /generate` accepts:

- `X-Tenant-ID`
- `Idempotency-Key`
- a validated usage request body

Supported usage types:

- `api_call`
- `ai_tokens`

Requests are persisted to PostgreSQL through the service and repository layers.

### Idempotent retry proof

Test tenant:

`11111111-1111-1111-1111-111111111111`

Test idempotency key:

`stage2-idempotency-001`

The first request returned HTTP 200:

`{"event_id":"cdf0b3fc-f13b-4e83-b10d-cd14f41406f7","tenant_id":"11111111-1111-1111-1111-111111111111","usage_type":"api_call","quantity":1,"result":"dummy-generated-output"}`

The exact same request was sent a second time.

The second request also returned HTTP 200 with the exact same response and event ID.

PowerShell comparison reported:

`RESPONSES IDENTICAL`

PostgreSQL count for that tenant and idempotency key:

`1`

This proves a retry does not create a duplicate usage event.

### Conflicting retry proof

The same tenant and idempotency key were retried with a different valid request body.

Result:

`409 Conflict`

Response:

`{"detail":"Idempotency-Key was already used with a different request body."}`

PostgreSQL still contained exactly:

`1`

matching usage event.

### Tenant isolation proof

The same idempotency key `stage2-idempotency-001` was then used by the seeded Pro tenant:

`22222222-2222-2222-2222-222222222222`

The request succeeded with HTTP 200.

A PostgreSQL grouped query showed:

- Free tenant: 1 event
- Pro tenant: 1 event

This proves idempotency keys are scoped per tenant rather than globally.

### AI token metering proof

A request using `usage_type=ai_tokens` stored:

- quantity: 160
- input tokens: 100
- cached input tokens: 20
- output tokens: 30
- reasoning tokens: 10
- cost micro units: 0

The total quantity correctly equals:

`100 + 20 + 30 + 10 = 160`

`cost_micro_units` remains zero intentionally because pricing is implemented in a later stage.

### Concurrency safeguard

PostgreSQL has a unique constraint on:

`(tenant_id, idempotency_key)`

The metering service also handles an `IntegrityError` from concurrent duplicate inserts by rolling back, loading the already-created event, validating its request fingerprint, and returning its stored response.
## Stage 3 - Monthly Quota Enforcement

Status: complete.

### Usage summary

`GET /usage` returns the tenant's:

- active plan
- subscription status
- UTC monthly period
- API call usage and limit
- AI token usage and limit
- remaining quota for both usage types

For the seeded Free tenant the limits are:

- API calls: 1,000/month
- AI tokens: 100,000/month

Quota periods use UTC calendar months.

### API call boundary proof

The Free tenant was prepared with 999 API calls in the current UTC month.

`GET /usage` reported:

- used: 999
- limit: 1000
- remaining: 1

The next `POST /generate` succeeded with HTTP 200.

After that request:

- used: 1000
- limit: 1000
- remaining: 0

A further API-call request returned:

`429 Too Many Requests`

Response:

`{"detail":"Monthly api_call quota exceeded: 1000/1000 used; requested 1."}`

The database remained at exactly 1,000 API calls and no usage event was created for the rejected request.

This proves the exact quota boundary succeeds and only the request beyond the limit is blocked.

### AI token boundary proof

The Free tenant was prepared with 99,999 AI tokens in the current UTC month.

`GET /usage` reported:

- used: 99999
- limit: 100000
- remaining: 1

A one-token `POST /generate` request succeeded with HTTP 200.

After that request:

- used: 100000
- limit: 100000
- remaining: 0

A further one-token request returned:

`429 Too Many Requests`

Response:

`{"detail":"Monthly ai_tokens quota exceeded: 100000/100000 used; requested 1."}`

PostgreSQL remained at exactly 100,000 AI tokens and the rejected idempotency key had zero rows.

### Concurrency safety

Quota checking and usage insertion are protected by a tenant row lock using PostgreSQL `FOR UPDATE`.

After obtaining the tenant lock, the service re-checks the idempotency key before calculating quota. This prevents concurrent requests for the same tenant from both observing the same remaining quota and exceeding the plan boundary.

The quota check and usage-event insert therefore occur within the same database transaction.

## Stage 4 - Stripe-Compatible Checkout + Webhooks

Status: complete.

### Checkout flow

`POST /billing/checkout` was tested with the seeded Free tenant:

`11111111-1111-1111-1111-111111111111`

The endpoint returned a Stripe-compatible mock Checkout Session with:

- object: `checkout.session`
- mode: `subscription`
- provider mode: `mock`
- target plan: `pro`
- price ID: `price_flyrank_pro_mock`

Creating the Checkout Session did not change the tenant's subscription.

`GET /usage` remained:

- plan: `free`
- API-call limit: 1,000
- AI-token limit: 100,000

This proves billing state is not trusted from the client-side Checkout action.

### Valid signed checkout webhook

A `checkout.session.completed` fixture was serialized to exact UTF-8 bytes.

The `Stripe-Signature` header was generated with HMAC-SHA256 over:

`<unix_timestamp>.<raw_request_body>`

using the configured mocked/test webhook secret.

The webhook returned HTTP 200:

`{"received":true,"event_id":"evt_stage4_checkout_001","event_type":"checkout.session.completed","duplicate":false,"ignored":false}`

After processing, `GET /usage` reported:

- plan: `pro`
- subscription status: `active`
- API-call limit: 10,000
- AI-token limit: 1,000,000

This proves the verified webhook upgraded Free to Pro and the Stage 3 quota service immediately consumed the new plan limits.

### Duplicate webhook event proof

The exact same signed webhook was replayed.

The API returned HTTP 200 with:

`"duplicate": true`

PostgreSQL query for:

`evt_stage4_checkout_001`

reported exactly:

`1`

stored webhook-event row.

This proves duplicate event IDs have no second side effect.

### Forged-signature proof

A new checkout event used a current timestamp but a deliberately incorrect HMAC signature.

Result:

`400 Bad Request`

Response:

`{"detail":"Stripe webhook signature verification failed."}`

PostgreSQL count for the forged event ID:

`0`

The tenant remained on Pro with:

- API-call limit: 10,000
- AI-token limit: 1,000,000

This proves signature verification occurs before database mutation.

### Subscription updated proof

A valid signed:

`customer.subscription.updated`

event returned HTTP 200 with:

`"duplicate": false`

PostgreSQL showed:

- plan: `pro`
- status: `active`
- Stripe customer: `cus_stage4_001`
- Stripe subscription: `sub_stage4_001`
- current period start: `2026-08-01 00:00:00+00`
- current period end: `2026-09-01 00:00:00+00`

`GET /usage` continued to report the Pro limits.

### Subscription deleted proof

A valid signed:

`customer.subscription.deleted`

event returned HTTP 200 with:

`"duplicate": false`

PostgreSQL then showed:

- plan: `free`
- status: `canceled`
- Stripe customer: `cus_stage4_001`
- Stripe subscription: `sub_stage4_001`

The webhook-event table contained one row for each required event:

- `checkout.session.completed`
- `customer.subscription.updated`
- `customer.subscription.deleted`

### Payment-provider scope

No live payment was executed.

The project uses the FlyRank-approved mocked/test-fixture path while preserving Stripe-style Checkout, raw-body HMAC verification, event replay deduplication, and subscription synchronization.

## Stage 5 - Cost Calculation and Monthly Rollup

Status: complete.

### Pricing configuration

Costs use integer micro-units rather than floating-point money.

Pinned demo rates:

- API call: 100 micro-units per call
- fresh input token: 2 micro-units per token
- cached input token: 1 micro-unit per token
- output token: 8 micro-units per token
- reasoning token: 8 micro-units per token

Reasoning tokens use the output-token rate directly.

Cached input is cheaper than fresh input.

### Independent line-item pricing proof

The seeded Free tenant was reset to zero current-month usage.

Five separate events were generated.

PostgreSQL recorded:

`stage5-api-001`

- usage type: `api_call`
- quantity: 1
- cost: 100 micro-units

`stage5-input-001`

- fresh input tokens: 100
- cost: 200 micro-units

Calculation:

`100 * 2 = 200`

`stage5-cached-001`

- cached input tokens: 100
- cost: 100 micro-units

Calculation:

`100 * 1 = 100`

This proves cached input is cheaper than fresh input.

`stage5-output-001`

- output tokens: 100
- cost: 800 micro-units

Calculation:

`100 * 8 = 800`

`stage5-reasoning-001`

- reasoning tokens: 100
- cost: 800 micro-units

Calculation:

`100 * 8 = 800`

The reasoning-token result exactly matches the output-token rate.

### Exact monthly rollup proof

The five persisted events produced:

- events: 5
- API calls: 1
- AI tokens: 400
- summed quantities: 401

Exact cost:

`100 + 200 + 100 + 800 + 800 = 2000 micro-units`

PostgreSQL returned:

`total_cost_micro_units = 2000`

`GET /usage` independently returned:

- API calls used: 1
- AI tokens used: 400
- API calls remaining: 999
- AI tokens remaining: 99,600
- `cost_micro_units`: 2,000

This proves the monthly API rollup matches the persisted event costs exactly.

### Idempotent billing proof

The reasoning-token request was replayed with the same tenant, request body, and idempotency key:

`stage5-reasoning-001`

The API returned the original event ID.

After the replay PostgreSQL still reported:

- events: 5
- total cost: 2,000 micro-units

`GET /usage` also remained at:

`cost_micro_units = 2000`

Therefore retry-safe metering also prevents duplicate billing.

## Stage 6 - Durable Background Usage Audit

Status: complete.

### Architecture

The background-job system uses PostgreSQL as the durable queue and a separate Docker `worker` service.

The API request path only persists a pending job. The worker independently claims and processes jobs.

Quota enforcement continues to use the original `usage_events` source of truth and does not depend on the background audit.

### Successful asynchronous execution

A usage-audit job was submitted for the seeded Free tenant.

Observed enqueue behavior:

- request duration: 55 ms
- initial status: `pending`
- initial attempts: `0`
- maximum attempts: `3`

The configured slow audit work takes approximately two seconds, so the 55 ms enqueue proves the request did not wait for the slow processing.

The worker later completed the job with:

- status: `done`
- attempts: `1`
- finished timestamp populated
- result populated

The audit result contained:

- plan: `free`
- API calls: `1`
- AI tokens: `400`
- cost micro-units: `2000`
- UTC period boundaries

Worker logs recorded:

`usage_audit_started ... attempt=1/3`

followed later by:

`usage_audit_completed ... attempt=1 cost_micro_units=2000`

Direct PostgreSQL proof:

`done|1|3|2000|t`

This proves successful work occurred outside the HTTP request path and was persisted durably.

### Bounded retry and failure alert proof

A second job was submitted with development-only deterministic failure simulation enabled.

Observed enqueue behavior:

- request duration: 52 ms
- initial status: `pending`
- initial attempts: `0`
- maximum attempts: `3`

Worker execution sequence:

`attempt=1/3`

followed by:

`usage_audit_retry_scheduled ... attempt=1/3`

Then:

`attempt=2/3`

followed by:

`usage_audit_retry_scheduled ... attempt=2/3`

Finally:

`attempt=3/3`

followed by:

`ALERT usage_audit_failed ... attempts=3`

The final API state reported:

- status: `failed`
- attempts: `3`
- max attempts: `3`
- simulated failure: `true`
- finished timestamp populated
- last error: `Simulated usage-audit failure for retry proof.`

Direct PostgreSQL proof:

`failed|3|3|t|Simulated usage-audit failure for retry proof.|t`

Therefore retries are bounded and an exhausted job emits an explicit failure alert.

### Regression proof

After the deliberately failed background job:

- `GET /health` returned HTTP 200
- current usage remained 1 API call
- current AI-token usage remained 400
- current monthly cost remained 2,000 micro-units

The background job therefore does not mutate or replace the authoritative usage-metering state.

## Final Evaluator Acceptance Probes - 2026-08-30

These probes were executed after deleting the existing Docker PostgreSQL volume and booting the project from a clean state using the documented `capstone.yaml` run and seed commands.

### Fresh-stack boot proof

Executed:

`docker compose down -v`

Then:

`docker compose up --build -d`

Observed:

- PostgreSQL container: healthy
- FastAPI container: healthy
- background worker: running
- Alembic current revision: `6e7a9c2d4f10 (head)`
- `alembic check`: `No new upgrade operations detected.`
- seed command completed successfully
- `GET /health`: HTTP 200 with `{"status":"ok"}`

This proves the documented run + seed path works from an empty database.

### Probe 1 - Retry-safe idempotent metering

Free tenant:

`11111111-1111-1111-1111-111111111111`

The same `POST /generate` API-call request was sent twice with:

`Idempotency-Key: probe1-idempotency-001`

Both requests returned HTTP 200.

Both responses were byte-for-byte identical.

Both returned the same usage event:

`9cb05407-851c-45ae-8dbd-1c81fda62469`

Checks:

`EXACT BODY MATCH: True`

`SAME EVENT: True`

PostgreSQL count for the tenant + idempotency key:

`1`

`GET /usage` afterward reported:

- API calls: 1
- AI tokens: 0
- cost: 100 micro-units

Therefore a retried billable action is recorded exactly once and the retry mirrors the original response.

### Probe 2 - Exact quota boundary

The Free tenant had a monthly AI-token quota of:

`100000`

A request for exactly 100,000 fresh input tokens returned HTTP 200.

`GET /usage` then reported:

- AI tokens used: 100000
- AI tokens remaining: 0
- API calls used: 1
- cost: 200100 micro-units

A new request for one additional AI token using:

`Idempotency-Key: probe2-over-001`

returned:

`429 Too Many Requests`

PostgreSQL count for the rejected idempotency key:

`0`

Final PostgreSQL AI-token total:

`100000`

Final `GET /usage` remained exactly:

- API calls: 1
- AI tokens: 100000
- AI tokens remaining: 0
- cost: 200100 micro-units

Therefore a request that reaches the documented quota boundary is allowed, the next request is rejected, and rejected usage is not persisted.

### Probe 3 - Checkout + verified subscription upgrade

`POST /billing/checkout` for the Free tenant returned HTTP 200 with:

- object: `checkout.session`
- mode: `subscription`
- provider mode: `mock`
- target plan: `pro`
- price ID: `price_flyrank_pro_mock`

Immediately after checkout creation, `GET /usage` still reported:

- plan: `free`
- API-call limit: 1000
- AI-token limit: 100000

Therefore the client-side checkout action itself did not mutate billing truth.

A correctly signed `checkout.session.completed` event was then submitted:

`evt_probe3_checkout_001`

Webhook result:

- HTTP 200
- duplicate: false
- ignored: false

After the verified webhook, `GET /usage` reported:

- plan: `pro`
- subscription status: `active`
- API-call limit: 10000
- AI-token limit: 1000000
- API calls used: 1
- AI tokens used: 100000
- API calls remaining: 9999
- AI tokens remaining: 900000
- cost: 200100 micro-units

PostgreSQL subscription proof:

`pro|active|cus_probe3_001|sub_probe3_001`

Stored webhook-event count:

`1`

Therefore verified payment-provider state, not the checkout request itself, changes the tenant plan and the quota service immediately uses the new limits.

### Probe 4 - Forged webhook + replay safety

A new `checkout.session.completed` event:

`evt_probe4_forged_001`

was sent with an invalid signature.

Result:

`400 Bad Request`

PostgreSQL stored-event count for the forged event:

`0`

Subscription remained:

`pro|active|cus_probe3_001|sub_probe3_001`

Therefore signature verification occurs before database mutation.

The valid Probe 3 event:

`evt_probe3_checkout_001`

was then replayed with a fresh valid signature.

Response:

- HTTP 200
- duplicate: true
- ignored: false

PostgreSQL still contained exactly:

`1`

row for that event ID.

Subscription remained:

`pro|active|cus_probe3_001|sub_probe3_001`

Usage remained:

- API calls: 1
- AI tokens: 100000
- cost: 200100 micro-units

Therefore a valid event replay is processed exactly once.

### Probe 5 - Exact pricing rules

The untouched seeded Pro tenant started with zero usage and zero cost.

Five deterministic usage events were recorded:

`probe5-api-001`

`api_call|1|0|0|0|0|100`

`probe5-input-001`

`ai_tokens|100|100|0|0|0|200`

`probe5-cached-001`

`ai_tokens|100|0|100|0|0|100`

`probe5-output-001`

`ai_tokens|100|0|0|100|0|800`

`probe5-reasoning-001`

`ai_tokens|100|0|0|0|100|800`

The rules therefore produced:

- 1 API call × 100 = 100
- 100 fresh input × 2 = 200
- 100 cached input × 1 = 100
- 100 output × 8 = 800
- 100 reasoning × output rate 8 = 800

PostgreSQL exact aggregate:

`5|401|2000`

`GET /usage` independently reported:

- API calls: 1
- AI tokens: 400
- API calls remaining: 9999
- AI tokens remaining: 999600
- cost: 2000 micro-units

Therefore cached input is priced below fresh input, reasoning uses the output-token rate, and the API rollup exactly matches persisted integer costs.

## Final Requirements Self-Check

The final implementation satisfies the capstone contract with runtime proof:

- Idempotent metering: proved by Probe 1 and the database uniqueness constraint.
- Exact quota enforcement: proved by Probe 2.
- Correct 429 quota response: proved by Probe 2.
- Monthly usage and cost rollup: proved by Probes 2 and 5.
- Cached-input pricing: proved by Probe 5.
- Reasoning-token pricing as output: proved by Probe 5.
- Pricing constants pinned in configuration: proved by Stage 5 implementation and Probe 5.
- Checkout flow: proved by Probe 3.
- Verified webhook subscription synchronization: proved by Probe 3.
- Forged-webhook rejection: proved by Probe 4.
- Webhook replay deduplication: proved by Probe 4.
- PostgreSQL persistence and migrations: proved by the clean-stack migration run.
- Tenant isolation: tenant-scoped APIs and persistence were implemented throughout the metering, usage, subscription, and background-job layers.
- README architecture, run instructions, seed instructions, and limitations: present.
- Required submission-pack files: present.

Shared capstone requirements:

- Layered architecture: HTTP routes, services, repositories, schemas/models are separated.
- Boundary validation: malformed and invalid requests return clean 4xx responses.
- Background job: Stage 6 proves slow work runs in a separate worker with bounded retries and an explicit terminal failure alert.
- Real persistence: PostgreSQL schema is managed through Alembic migrations with indexes and tenant-scoped rows.
- Idempotency: usage requests and Stripe webhook events both have retry-safe deduplication.
- Secrets: runtime configuration uses environment settings; `.env` is ignored and `.env.example` contains safe placeholders.
- AI-call cost guard: not applicable to this core because no external AI model is called; simulated token counts are the billable product usage being metered.

No stretch goals were added. The implementation intentionally stays within the required core scope.
