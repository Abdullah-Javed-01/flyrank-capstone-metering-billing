import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.metering import GenerateRequest, GenerateResponse
from app.services.quota_service import (
    QuotaExceededError,
    SubscriptionUnavailableError,
)
from app.services.meter_service import (
    IdempotencyConflictError,
    TenantNotFoundError,
    meter_generate_request,
)


router = APIRouter(tags=["metering"])


@router.post(
    "/generate",
    response_model=GenerateResponse,
)
def generate(
    request: GenerateRequest,
    db: Annotated[Session, Depends(get_db)],
    x_tenant_id: Annotated[
        str,
        Header(alias="X-Tenant-ID"),
    ],
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key"),
    ],
) -> GenerateResponse:
    try:
        tenant_id = uuid.UUID(x_tenant_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="X-Tenant-ID must be a valid UUID.",
        ) from exc

    idempotency_key = idempotency_key.strip()

    if not idempotency_key:
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key must not be empty.",
        )

    if len(idempotency_key) > 255:
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key must be at most 255 characters.",
        )

    try:
        response = meter_generate_request(
            db=db,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            request=request,
        )
    except TenantNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except QuotaExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
        ) from exc
    except SubscriptionUnavailableError as exc:
        raise HTTPException(
            status_code=402,
            detail=str(exc),
        ) from exc
    except IdempotencyConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return GenerateResponse.model_validate(response)
