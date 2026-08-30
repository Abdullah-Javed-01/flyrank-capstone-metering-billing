import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UsageAuditJob


def add_usage_audit_job(
    db: Session,
    job: UsageAuditJob,
) -> None:
    db.add(job)


def get_usage_audit_job(
    db: Session,
    tenant_id: uuid.UUID,
    job_id: uuid.UUID,
) -> UsageAuditJob | None:
    statement = select(UsageAuditJob).where(
        UsageAuditJob.id == job_id,
        UsageAuditJob.tenant_id == tenant_id,
    )

    return db.scalar(statement)


def get_usage_audit_job_by_id(
    db: Session,
    job_id: uuid.UUID,
) -> UsageAuditJob | None:
    return db.get(UsageAuditJob, job_id)


def claim_next_usage_audit_job(
    db: Session,
) -> UsageAuditJob | None:
    now = datetime.now(timezone.utc)

    statement = (
        select(UsageAuditJob)
        .where(
            UsageAuditJob.status == "pending",
            UsageAuditJob.next_attempt_at <= now,
        )
        .order_by(UsageAuditJob.created_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )

    job = db.scalar(statement)

    if job is None:
        return None

    job.status = "running"
    job.attempts += 1
    job.updated_at = now

    db.commit()
    db.refresh(job)

    return job


def mark_usage_audit_done(
    db: Session,
    job: UsageAuditJob,
    result: dict[str, Any],
) -> None:
    now = datetime.now(timezone.utc)

    job.status = "done"
    job.result_json = result
    job.last_error = None
    job.updated_at = now
    job.finished_at = now

    db.commit()


def record_usage_audit_failure(
    db: Session,
    job: UsageAuditJob,
    error: str,
) -> bool:
    now = datetime.now(timezone.utc)

    job.last_error = error
    job.updated_at = now

    if job.attempts >= job.max_attempts:
        job.status = "failed"
        job.finished_at = now
        db.commit()
        return True

    backoff_seconds = 2 ** (job.attempts - 1)

    job.status = "pending"
    job.next_attempt_at = now + timedelta(
        seconds=backoff_seconds
    )

    db.commit()

    return False
