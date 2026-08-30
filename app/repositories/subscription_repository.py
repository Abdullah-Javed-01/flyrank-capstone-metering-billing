import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Plan, Subscription


def get_subscription_and_plan(
    db: Session,
    tenant_id: uuid.UUID,
) -> tuple[Subscription, Plan] | None:
    statement = (
        select(Subscription, Plan)
        .join(Plan, Subscription.plan_id == Plan.id)
        .where(Subscription.tenant_id == tenant_id)
    )

    row = db.execute(statement).one_or_none()

    if row is None:
        return None

    return row.Subscription, row.Plan
