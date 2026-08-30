import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Tenant


def get_tenant(
    db: Session,
    tenant_id: uuid.UUID,
) -> Tenant | None:
    return db.get(Tenant, tenant_id)


def get_tenant_for_update(
    db: Session,
    tenant_id: uuid.UUID,
) -> Tenant | None:
    statement = (
        select(Tenant)
        .where(Tenant.id == tenant_id)
        .with_for_update()
    )

    return db.scalar(statement)
