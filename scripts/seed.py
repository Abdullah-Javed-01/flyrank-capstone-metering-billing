import uuid

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Plan, Subscription, Tenant


FREE_TENANT_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
PRO_TENANT_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")

FREE_API_CALL_LIMIT = 1_000
FREE_AI_TOKEN_LIMIT = 100_000

PRO_API_CALL_LIMIT = 10_000
PRO_AI_TOKEN_LIMIT = 1_000_000


def seed_plans(db):
    settings = get_settings()

    plan_specs = {
        "free": {
            "api_call_limit": FREE_API_CALL_LIMIT,
            "ai_token_limit": FREE_AI_TOKEN_LIMIT,
            "stripe_price_id": None,
        },
        "pro": {
            "api_call_limit": PRO_API_CALL_LIMIT,
            "ai_token_limit": PRO_AI_TOKEN_LIMIT,
            "stripe_price_id": settings.stripe_pro_price_id,
        },
    }

    plans = {}

    for code, values in plan_specs.items():
        plan = db.scalar(select(Plan).where(Plan.code == code))

        if plan is None:
            plan = Plan(
                code=code,
                api_call_limit=values["api_call_limit"],
                ai_token_limit=values["ai_token_limit"],
                stripe_price_id=values["stripe_price_id"],
            )
            db.add(plan)
            db.flush()
        else:
            plan.api_call_limit = values["api_call_limit"]
            plan.ai_token_limit = values["ai_token_limit"]
            plan.stripe_price_id = values["stripe_price_id"]

        plans[code] = plan

    return plans


def seed_tenant(db, tenant_id, name):
    tenant = db.get(Tenant, tenant_id)

    if tenant is None:
        tenant = Tenant(
            id=tenant_id,
            name=name,
        )
        db.add(tenant)
        db.flush()
    else:
        tenant.name = name

    return tenant


def seed_subscription(db, tenant_id, plan_id):
    subscription = db.scalar(
        select(Subscription).where(
            Subscription.tenant_id == tenant_id
        )
    )

    if subscription is None:
        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan_id,
            status="active",
        )
        db.add(subscription)
    else:
        subscription.plan_id = plan_id
        subscription.status = "active"
        subscription.stripe_customer_id = None
        subscription.stripe_subscription_id = None
        subscription.current_period_start = None
        subscription.current_period_end = None


def main():
    with SessionLocal() as db:
        plans = seed_plans(db)

        seed_tenant(
            db,
            FREE_TENANT_ID,
            "Demo Free Tenant",
        )
        seed_tenant(
            db,
            PRO_TENANT_ID,
            "Demo Pro Tenant",
        )

        seed_subscription(
            db,
            FREE_TENANT_ID,
            plans["free"].id,
        )
        seed_subscription(
            db,
            PRO_TENANT_ID,
            plans["pro"].id,
        )

        db.commit()

    print("Seed complete.")
    print(f"Free tenant: {FREE_TENANT_ID}")
    print(f"Pro tenant:  {PRO_TENANT_ID}")


if __name__ == "__main__":
    main()
