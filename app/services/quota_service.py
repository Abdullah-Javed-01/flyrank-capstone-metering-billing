import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.repositories.subscription_repository import (
    get_subscription_and_plan,
)
from app.repositories.usage_repository import get_monthly_usage


class SubscriptionUnavailableError(Exception):
    pass


class QuotaExceededError(Exception):
    pass


def utc_month_bounds(
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    now = now or datetime.now(timezone.utc)

    period_start = datetime(
        now.year,
        now.month,
        1,
        tzinfo=timezone.utc,
    )

    if now.month == 12:
        period_end = datetime(
            now.year + 1,
            1,
            1,
            tzinfo=timezone.utc,
        )
    else:
        period_end = datetime(
            now.year,
            now.month + 1,
            1,
            tzinfo=timezone.utc,
        )

    return period_start, period_end


def get_usage_summary(
    db: Session,
    tenant_id: uuid.UUID,
) -> dict:
    subscription_plan = get_subscription_and_plan(
        db,
        tenant_id,
    )

    if subscription_plan is None:
        raise SubscriptionUnavailableError(
            "Tenant does not have a subscription."
        )

    subscription, plan = subscription_plan

    if subscription.status != "active":
        raise SubscriptionUnavailableError(
            f"Subscription is not active: {subscription.status}."
        )

    period_start, period_end = utc_month_bounds()

    totals = get_monthly_usage(
        db,
        tenant_id,
        period_start,
        period_end,
    )

    api_calls = totals["api_call"]
    ai_tokens = totals["ai_tokens"]

    return {
        "tenant_id": tenant_id,
        "plan": plan.code,
        "subscription_status": subscription.status,
        "period_start": period_start,
        "period_end": period_end,
        "usage": {
            "api_calls": api_calls,
            "ai_tokens": ai_tokens,
        },
        "limits": {
            "api_calls": plan.api_call_limit,
            "ai_tokens": plan.ai_token_limit,
        },
        "remaining": {
            "api_calls": max(
                plan.api_call_limit - api_calls,
                0,
            ),
            "ai_tokens": max(
                plan.ai_token_limit - ai_tokens,
                0,
            ),
        },
        "cost_micro_units": totals["cost_micro_units"],
    }


def enforce_quota(
    db: Session,
    tenant_id: uuid.UUID,
    usage_type: str,
    requested_quantity: int,
) -> None:
    summary = get_usage_summary(
        db,
        tenant_id,
    )

    if usage_type == "api_call":
        current_usage = summary["usage"]["api_calls"]
        limit = summary["limits"]["api_calls"]
    else:
        current_usage = summary["usage"]["ai_tokens"]
        limit = summary["limits"]["ai_tokens"]

    if current_usage + requested_quantity > limit:
        raise QuotaExceededError(
            f"Monthly {usage_type} quota exceeded: "
            f"{current_usage}/{limit} used; "
            f"requested {requested_quantity}."
        )
