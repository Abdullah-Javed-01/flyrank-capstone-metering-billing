import uuid

from sqlalchemy import select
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
