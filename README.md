# FlyRank Capstone — Usage Metering & Billing Engine

Backend AI Engineering capstone for the FlyRank Internship.

## Status

Stage 0 — Design.

No application code has been implemented yet.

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

Stage 0 contains design and repository setup only.

The API, database migrations, Docker stack, seed command, billing logic, background job, and Stripe-compatible flow will be implemented in later stages.
