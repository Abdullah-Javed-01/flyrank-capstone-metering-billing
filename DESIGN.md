# Stage 0 Design — Usage Metering & Billing Engine

## Problem and Scope

The service answers three questions for each tenant: how much has been used, what does that usage cost, and whether the tenant has reached its subscription limits.

Core scope is deliberately limited to two plans (Free and Pro), two usage types (API calls and AI tokens), and one dummy billable endpoint.

Explicit non-goals for the core are live payments, invoicing, proration, and overage billing.

Stripe behavior will follow the required Stripe-style API and webhook rules. Because account access is unavailable locally, the project will support the FlyRank-approved mocked/test-fixture path while preserving checkout, signed-webhook, replay-deduplication, and subscription-sync semantics. Live Stripe mode will never be used.

## Plans and Quotas

| Plan | API calls / month | AI tokens / month |
| --- | ---: | ---: |
| Free | 1,000 | 100,000 |
| Pro | 10,000 | 1,000,000 |

Quota periods use UTC calendar months.

A request is allowed when:

current_usage + requested_usage <= limit

Therefore a request that reaches the exact quota is allowed. The next request exceeding the limit returns 429 with a clear quota-exceeded message.

402 is reserved for subscription/payment states where billable access requires an upgrade or valid paid subscription.

## Data Model

`tenants`
- id UUID primary key
- name
- created_at

`plans`
- id primary key
- code UNIQUE (`free`, `pro`)
- api_call_limit
- ai_token_limit
- stripe_price_id nullable

`subscriptions`
- id UUID primary key
- tenant_id UNIQUE foreign key
- plan_id foreign key
- status
- stripe_customer_id nullable
- stripe_subscription_id nullable
- current_period_start / current_period_end
- updated_at

`usage_events`
- id UUID primary key
- tenant_id foreign key
- usage_type (`api_call` or `ai_tokens`)
- quantity
- input_tokens
- cached_input_tokens
- output_tokens
- reasoning_tokens
- cost_micro_units
- idempotency_key
- request_fingerprint
- response_json
- created_at
- UNIQUE (tenant_id, idempotency_key)
- index on (tenant_id, created_at)

`stripe_webhook_events`
- event_id primary key
- event_type
- processed_at

The fifth table exists specifically to make webhook replay processing idempotent.

All tenant-facing reads and writes are scoped by tenant_id.

Money is represented only with integer cents or micro-units. Floating-point money values are not allowed.

## Metering API Contract

`POST /generate`

Headers:
- `X-Tenant-ID`
- `Idempotency-Key`

The request records one billable usage event.

For `api_call`, quantity is one API call.

For `ai_tokens`, the request supplies the relevant fresh-input, cached-input, output, and reasoning token counts. These remain separate for pricing. Reasoning tokens are priced as output tokens, and cached-input tokens have their own cheaper price.

`GET /usage`

Returns the current tenant's monthly usage, limits, plan, and calculated cost.

`POST /billing/checkout`

Starts the Pro subscription flow through the configured Stripe-compatible provider.

`POST /webhooks/stripe`

Accepts signed Stripe-compatible subscription events. Invalid signatures return 400. Already-processed event IDs have no second side effect.

## Idempotency and Concurrency

The database is the final duplicate-prevention authority.

The first billable request stores its `(tenant_id, idempotency_key)`, request fingerprint, usage event, and original response inside the same transaction.

A retry using the same tenant, key, and request fingerprint returns the stored original response and creates no new usage event.

Reusing the same key with a different request payload is rejected as an idempotency conflict.

The unique database constraint protects against concurrent duplicate requests.

Quota checking and usage insertion will execute in one transaction with tenant-level locking so concurrent requests cannot both pass the same remaining quota.

## Layer Sketch

Client
  -> FastAPI HTTP layer
      -> MeterService
      -> QuotaService
      -> PricingService
      -> SubscriptionService
          -> repository/data layer
              -> PostgreSQL

Stripe-compatible test/mock provider
  -> signed webhook
      -> webhook verification + event deduplication
          -> SubscriptionService
              -> PostgreSQL

A later background usage-audit job will satisfy the shared background-job requirement with retries and explicit failure logging. Request-path quota correctness will continue to rely on source usage events rather than that background job.

Pricing constants will be pinned in configuration before the cost/finalization stage and proved with exact integer totals in EVIDENCE.md.
