import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.audit_job_repository import (
    get_usage_audit_job,
)
from app.schemas.jobs import (
    UsageAuditJobRequest,
    UsageAuditJobResponse,
)
from app.services.audit_job_service import (
    UsageAuditSimulationNotAllowedError,
    UsageAuditTenantNotFoundError,
    enqueue_usage_audit,
)


router = APIRouter(tags=["jobs"])


def parse_tenant_id(raw_tenant_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw_tenant_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="X-Tenant-ID must be a valid UUID.",
        ) from exc


@router.post(
    "/jobs/usage-audit",
    response_model=UsageAuditJobResponse,
    status_code=202,
)
def create_usage_audit_job(
    request: UsageAuditJobRequest,
    db: Annotated[Session, Depends(get_db)],
    x_tenant_id: Annotated[
        str,
        Header(alias="X-Tenant-ID"),
    ],
) -> UsageAuditJobResponse:
    tenant_id = parse_tenant_id(x_tenant_id)

    try:
        job = enqueue_usage_audit(
            db=db,
            tenant_id=tenant_id,
            simulate_failure=request.simulate_failure,
            settings=get_settings(),
        )
    except UsageAuditTenantNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except UsageAuditSimulationNotAllowedError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return UsageAuditJobResponse.model_validate(job)


@router.get(
    "/jobs/usage-audit/{job_id}",
    response_model=UsageAuditJobResponse,
)
def get_usage_audit_job_status(
    job_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    x_tenant_id: Annotated[
        str,
        Header(alias="X-Tenant-ID"),
    ],
) -> UsageAuditJobResponse:
    tenant_id = parse_tenant_id(x_tenant_id)

    job = get_usage_audit_job(
        db=db,
        tenant_id=tenant_id,
        job_id=job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Usage audit job was not found.",
        )

    return UsageAuditJobResponse.model_validate(job)
