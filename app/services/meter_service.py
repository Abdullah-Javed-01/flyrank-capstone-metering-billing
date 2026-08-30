import hashlib
import json
import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import UsageEvent
from app.repositories.tenant_repository import get_tenant_for_update
from app.repositories.usage_repository import (
    add_usage_event,
    get_by_idempotency_key,
)
from app.schemas.metering import GenerateRequest
from app.services.pricing_service import calculate_cost_micro_units
from app.services.quota_service import enforce_quota


class TenantNotFoundError(Exception):
    pass


class IdempotencyConflictError(Exception):
    pass


def build_request_fingerprint(request: GenerateRequest) -> str:
    canonical_payload = json.dumps(
        request.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_payload.encode("utf-8")
    ).hexdigest()


def resolve_existing_event(
    event: UsageEvent,
    request_fingerprint: str,
) -> dict[str, Any]:
    if event.request_fingerprint != request_fingerprint:
        raise IdempotencyConflictError(
            "Idempotency-Key was already used with a different request body."
        )

    return event.response_json


def meter_generate_request(
    db: Session,
    tenant_id: uuid.UUID,
    idempotency_key: str,
    request: GenerateRequest,
) -> dict[str, Any]:
    request_fingerprint = build_request_fingerprint(request)

    existing_event = get_by_idempotency_key(
        db,
        tenant_id,
        idempotency_key,
    )

    if existing_event is not None:
        return resolve_existing_event(
            existing_event,
            request_fingerprint,
        )

    tenant = get_tenant_for_update(
        db,
        tenant_id,
    )

    if tenant is None:
        raise TenantNotFoundError(
            f"Tenant {tenant_id} was not found."
        )

    # Re-check after acquiring the tenant lock.
    # A concurrent request may have created the event
    # while this request was waiting for the lock.
    existing_event = get_by_idempotency_key(
        db,
        tenant_id,
        idempotency_key,
    )

    if existing_event is not None:
        return resolve_existing_event(
            existing_event,
            request_fingerprint,
        )

    quantity = request.metered_quantity

    enforce_quota(
        db=db,
        tenant_id=tenant_id,
        usage_type=request.usage_type,
        requested_quantity=quantity,
    )

    cost_micro_units = calculate_cost_micro_units(
        request=request,
        settings=get_settings(),
    )

    event_id = uuid.uuid4()

    response = {
        "event_id": str(event_id),
        "tenant_id": str(tenant_id),
        "usage_type": request.usage_type,
        "quantity": quantity,
        "result": "dummy-generated-output",
    }

    event = UsageEvent(
        id=event_id,
        tenant_id=tenant_id,
        usage_type=request.usage_type,
        quantity=quantity,
        input_tokens=request.input_tokens,
        cached_input_tokens=request.cached_input_tokens,
        output_tokens=request.output_tokens,
        reasoning_tokens=request.reasoning_tokens,
        cost_micro_units=cost_micro_units,
        idempotency_key=idempotency_key,
        request_fingerprint=request_fingerprint,
        response_json=response,
    )

    add_usage_event(db, event)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        existing_event = get_by_idempotency_key(
            db,
            tenant_id,
            idempotency_key,
        )

        if existing_event is None:
            raise

        return resolve_existing_event(
            existing_event,
            request_fingerprint,
        )

    return response
