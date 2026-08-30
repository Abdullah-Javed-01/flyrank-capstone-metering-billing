import logging
import time

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.repositories.audit_job_repository import (
    claim_next_usage_audit_job,
    get_usage_audit_job_by_id,
    mark_usage_audit_done,
    record_usage_audit_failure,
)
from app.services.audit_job_service import (
    perform_usage_audit,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s %(levelname)s "
        "%(name)s %(message)s"
    ),
)

logger = logging.getLogger("usage-audit-worker")


def process_one_job(settings: Settings) -> bool:
    with SessionLocal() as db:
        job = claim_next_usage_audit_job(db)

        if job is None:
            return False

        job_id = job.id
        tenant_id = job.tenant_id
        attempt = job.attempts

        logger.info(
            "usage_audit_started "
            "job_id=%s tenant_id=%s attempt=%s/%s",
            job_id,
            tenant_id,
            attempt,
            job.max_attempts,
        )

        try:
            result = perform_usage_audit(
                db=db,
                job=job,
                settings=settings,
            )

            mark_usage_audit_done(
                db=db,
                job=job,
                result=result,
            )

            logger.info(
                "usage_audit_completed "
                "job_id=%s tenant_id=%s "
                "attempt=%s cost_micro_units=%s",
                job_id,
                tenant_id,
                attempt,
                result["cost_micro_units"],
            )

        except Exception as exc:
            db.rollback()

            current_job = get_usage_audit_job_by_id(
                db,
                job_id,
            )

            if current_job is None:
                logger.error(
                    "ALERT usage_audit_job_missing "
                    "job_id=%s",
                    job_id,
                )
                return True

            final_failure = record_usage_audit_failure(
                db=db,
                job=current_job,
                error=str(exc),
            )

            if final_failure:
                logger.error(
                    "ALERT usage_audit_failed "
                    "job_id=%s tenant_id=%s "
                    "attempts=%s error=%s",
                    job_id,
                    tenant_id,
                    current_job.attempts,
                    exc,
                )
            else:
                logger.warning(
                    "usage_audit_retry_scheduled "
                    "job_id=%s tenant_id=%s "
                    "attempt=%s/%s next_attempt_at=%s "
                    "error=%s",
                    job_id,
                    tenant_id,
                    current_job.attempts,
                    current_job.max_attempts,
                    current_job.next_attempt_at.isoformat(),
                    exc,
                )

        return True


def main() -> None:
    settings = get_settings()

    logger.info(
        "usage_audit_worker_started "
        "poll_seconds=%s work_seconds=%s "
        "max_attempts=%s",
        settings.usage_audit_poll_seconds,
        settings.usage_audit_work_seconds,
        settings.usage_audit_max_attempts,
    )

    while True:
        try:
            processed = process_one_job(settings)
        except Exception:
            logger.exception(
                "ALERT usage_audit_worker_loop_error"
            )
            processed = False

        if not processed:
            time.sleep(
                settings.usage_audit_poll_seconds
            )


if __name__ == "__main__":
    main()
