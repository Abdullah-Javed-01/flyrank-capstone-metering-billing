import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Plan, StripeWebhookEvent, Subscription


def get_plan_by_code(
    db: Session,
    code: str,
) -> Plan | None:
    return db.scalar(
        select(Plan).where(Plan.code == code)
    )


def get_subscription_for_update(
    db: Session,
    tenant_id: uuid.UUID,
) -> Subscription | None:
    statement = (
        select(Subscription)
        .where(Subscription.tenant_id == tenant_id)
        .with_for_update()
    )

    return db.scalar(statement)


def get_subscription_by_stripe_id_for_update(
    db: Session,
    stripe_subscription_id: str,
) -> Subscription | None:
    statement = (
        select(Subscription)
        .where(
            Subscription.stripe_subscription_id
            == stripe_subscription_id
        )
        .with_for_update()
    )

    return db.scalar(statement)


def get_processed_webhook_event(
    db: Session,
    event_id: str,
) -> StripeWebhookEvent | None:
    return db.get(StripeWebhookEvent, event_id)


def add_processed_webhook_event(
    db: Session,
    event_id: str,
    event_type: str,
) -> None:
    db.add(
        StripeWebhookEvent(
            event_id=event_id,
            event_type=event_type,
        )
    )
