import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import UsageEvent


def get_by_idempotency_key(
    db: Session,
    tenant_id: uuid.UUID,
    idempotency_key: str,
) -> UsageEvent | None:
    statement = select(UsageEvent).where(
        UsageEvent.tenant_id == tenant_id,
        UsageEvent.idempotency_key == idempotency_key,
    )

    return db.scalar(statement)


def add_usage_event(
    db: Session,
    event: UsageEvent,
) -> None:
    db.add(event)


def get_monthly_usage(
    db: Session,
    tenant_id: uuid.UUID,
    period_start: datetime,
    period_end: datetime,
) -> dict[str, int]:
    statement = (
        select(
            UsageEvent.usage_type,
            func.coalesce(func.sum(UsageEvent.quantity), 0),
        )
        .where(
            UsageEvent.tenant_id == tenant_id,
            UsageEvent.created_at >= period_start,
            UsageEvent.created_at < period_end,
        )
        .group_by(UsageEvent.usage_type)
    )

    totals = {
        "api_call": 0,
        "ai_tokens": 0,
    }

    for usage_type, quantity in db.execute(statement):
        totals[usage_type] = int(quantity)

    cost_statement = select(
        func.coalesce(
            func.sum(UsageEvent.cost_micro_units),
            0,
        )
    ).where(
        UsageEvent.tenant_id == tenant_id,
        UsageEvent.created_at >= period_start,
        UsageEvent.created_at < period_end,
    )

    totals["cost_micro_units"] = int(
        db.scalar(cost_statement) or 0
    )

    return totals
