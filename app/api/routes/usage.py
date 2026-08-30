import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.tenant_repository import get_tenant
from app.schemas.usage import UsageSummaryResponse
from app.services.quota_service import (
    SubscriptionUnavailableError,
    get_usage_summary,
)


router = APIRouter(tags=["usage"])


@router.get(
    "/usage",
    response_model=UsageSummaryResponse,
)
def usage(
    db: Annotated[Session, Depends(get_db)],
    x_tenant_id: Annotated[
        str,
        Header(alias="X-Tenant-ID"),
    ],
) -> UsageSummaryResponse:
    try:
        tenant_id = uuid.UUID(x_tenant_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="X-Tenant-ID must be a valid UUID.",
        ) from exc

    if get_tenant(db, tenant_id) is None:
        raise HTTPException(
            status_code=404,
            detail=f"Tenant {tenant_id} was not found.",
        )

    try:
        summary = get_usage_summary(
            db,
            tenant_id,
        )
    except SubscriptionUnavailableError as exc:
        raise HTTPException(
            status_code=402,
            detail=str(exc),
        ) from exc

    return UsageSummaryResponse.model_validate(summary)
