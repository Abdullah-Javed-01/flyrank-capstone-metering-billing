import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import UsageAuditJob
from app.repositories.audit_job_repository import (
    add_usage_audit_job,
)
from app.repositories.tenant_repository import get_tenant
from app.services.quota_service import get_usage_summary


class UsageAuditTenantNotFoundError(Exception):
    pass


class UsageAuditSimulationNotAllowedError(Exception):
    pass


def enqueue_usage_audit(
    db: Session,
    tenant_id: uuid.UUID,
    simulate_failure: bool,
    settings: Settings,
) -> UsageAuditJob:
    if get_tenant(db, tenant_id) is None:
        raise UsageAuditTenantNotFoundError(
            f"Tenant {tenant_id} was not found."
        )

    if (
        simulate_failure
        and settings.environment.lower() == "production"
    ):
        raise UsageAuditSimulationNotAllowedError(
            "Failure simulation is disabled in production."
        )

    job = UsageAuditJob(
        tenant_id=tenant_id,
        status="pending",
        attempts=0,
        max_attempts=settings.usage_audit_max_attempts,
        simulate_failure=simulate_failure,
        next_attempt_at=datetime.now(timezone.utc),
    )

    add_usage_audit_job(db, job)
    db.commit()
    db.refresh(job)

    return job


def perform_usage_audit(
    db: Session,
    job: UsageAuditJob,
    settings: Settings,
) -> dict:
    time.sleep(settings.usage_audit_work_seconds)

    if job.simulate_failure:
        raise RuntimeError(
            "Simulated usage-audit failure for retry proof."
        )

    summary = get_usage_summary(
        db,
        job.tenant_id,
    )

    return {
        "tenant_id": str(job.tenant_id),
        "period_start": (
            summary["period_start"]
            .astimezone(timezone.utc)
            .isoformat()
        ),
        "period_end": (
            summary["period_end"]
            .astimezone(timezone.utc)
            .isoformat()
        ),
        "plan": summary["plan"],
        "api_calls": summary["usage"]["api_calls"],
        "ai_tokens": summary["usage"]["ai_tokens"],
        "cost_micro_units": summary["cost_micro_units"],
    }
