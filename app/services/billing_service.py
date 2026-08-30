import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.repositories.billing_repository import (
    add_processed_webhook_event,
    get_plan_by_code,
    get_processed_webhook_event,
    get_subscription_by_stripe_id_for_update,
    get_subscription_for_update,
)
from app.repositories.subscription_repository import (
    get_subscription_and_plan,
)
from app.repositories.tenant_repository import get_tenant


SUPPORTED_WEBHOOK_EVENTS = {
    "checkout.session.completed",
    "customer.subscription.updated",
    "customer.subscription.deleted",
}


class BillingTenantNotFoundError(Exception):
    pass


class BillingStateError(Exception):
    pass


class WebhookSignatureError(Exception):
    pass


class WebhookPayloadError(Exception):
    pass


def create_checkout_session(
    db: Session,
    tenant_id: uuid.UUID,
    settings: Settings,
) -> dict[str, Any]:
    if get_tenant(db, tenant_id) is None:
        raise BillingTenantNotFoundError(
            f"Tenant {tenant_id} was not found."
        )

    subscription_plan = get_subscription_and_plan(
        db,
        tenant_id,
    )

    if subscription_plan is None:
        raise BillingStateError(
            "Tenant does not have a subscription."
        )

    session_id = f"cs_test_{uuid.uuid4().hex}"

    return {
        "id": session_id,
        "object": "checkout.session",
        "mode": "subscription",
        "provider_mode": settings.billing_provider_mode,
        "checkout_url": (
            f"mock://stripe-checkout/{session_id}"
        ),
        "tenant_id": tenant_id,
        "target_plan": "pro",
        "price_id": settings.stripe_pro_price_id,
    }


def verify_stripe_signature(
    payload: bytes,
    signature_header: str,
    secret: str,
    tolerance_seconds: int,
) -> None:
    timestamp: int | None = None
    signatures: list[str] = []

    for component in signature_header.split(","):
        key, separator, value = component.strip().partition("=")

        if not separator:
            continue

        if key == "t":
            try:
                timestamp = int(value)
            except ValueError as exc:
                raise WebhookSignatureError(
                    "Invalid Stripe signature timestamp."
                ) from exc

        if key == "v1":
            signatures.append(value)

    if timestamp is None or not signatures:
        raise WebhookSignatureError(
            "Invalid Stripe-Signature header."
        )

    now = int(time.time())

    if abs(now - timestamp) > tolerance_seconds:
        raise WebhookSignatureError(
            "Stripe signature timestamp is outside tolerance."
        )

    signed_payload = (
        f"{timestamp}.".encode("utf-8")
        + payload
    )

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    if not any(
        hmac.compare_digest(
            expected_signature,
            candidate,
        )
        for candidate in signatures
    ):
        raise WebhookSignatureError(
            "Stripe webhook signature verification failed."
        )


def _required_string(
    value: Any,
    field_name: str,
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise WebhookPayloadError(
            f"Webhook field '{field_name}' is required."
        )

    return value


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None

    if not isinstance(value, str):
        raise WebhookPayloadError(
            "Expected Stripe identifier to be a string."
        )

    return value


def _tenant_id_from_metadata(
    stripe_object: dict[str, Any],
) -> uuid.UUID | None:
    metadata = stripe_object.get("metadata")

    if not isinstance(metadata, dict):
        return None

    raw_tenant_id = metadata.get("tenant_id")

    if raw_tenant_id is None:
        return None

    try:
        return uuid.UUID(str(raw_tenant_id))
    except ValueError as exc:
        raise WebhookPayloadError(
            "Webhook metadata.tenant_id must be a UUID."
        ) from exc


def _unix_datetime(
    value: Any,
) -> datetime | None:
    if value is None:
        return None

    if not isinstance(value, (int, float)):
        raise WebhookPayloadError(
            "Stripe period timestamps must be Unix numbers."
        )

    return datetime.fromtimestamp(
        int(value),
        tz=timezone.utc,
    )


def _get_event_object(
    event: dict[str, Any],
) -> dict[str, Any]:
    data = event.get("data")

    if not isinstance(data, dict):
        raise WebhookPayloadError(
            "Webhook data object is required."
        )

    stripe_object = data.get("object")

    if not isinstance(stripe_object, dict):
        raise WebhookPayloadError(
            "Webhook data.object is required."
        )

    return stripe_object


def _resolve_subscription(
    db: Session,
    stripe_object: dict[str, Any],
):
    tenant_id = _tenant_id_from_metadata(
        stripe_object
    )

    if tenant_id is not None:
        subscription = get_subscription_for_update(
            db,
            tenant_id,
        )

        if subscription is None:
            raise WebhookPayloadError(
                f"Tenant {tenant_id} has no subscription."
            )

        return subscription

    stripe_subscription_id = _required_string(
        stripe_object.get("id"),
        "data.object.id",
    )

    subscription = (
        get_subscription_by_stripe_id_for_update(
            db,
            stripe_subscription_id,
        )
    )

    if subscription is None:
        raise WebhookPayloadError(
            "Webhook could not be matched to a tenant."
        )

    return subscription


def _subscription_price_id(
    stripe_object: dict[str, Any],
) -> str:
    items = stripe_object.get("items")

    if not isinstance(items, dict):
        raise WebhookPayloadError(
            "Subscription items are required."
        )

    data = items.get("data")

    if not isinstance(data, list) or not data:
        raise WebhookPayloadError(
            "Subscription must contain a price."
        )

    first_item = data[0]

    if not isinstance(first_item, dict):
        raise WebhookPayloadError(
            "Invalid subscription item."
        )

    price = first_item.get("price")

    if not isinstance(price, dict):
        raise WebhookPayloadError(
            "Subscription price is required."
        )

    return _required_string(
        price.get("id"),
        "data.object.items.data[0].price.id",
    )


def _handle_checkout_completed(
    db: Session,
    stripe_object: dict[str, Any],
) -> None:
    tenant_id = _tenant_id_from_metadata(
        stripe_object
    )

    if tenant_id is None:
        raise WebhookPayloadError(
            "Checkout metadata.tenant_id is required."
        )

    subscription = get_subscription_for_update(
        db,
        tenant_id,
    )

    if subscription is None:
        raise WebhookPayloadError(
            f"Tenant {tenant_id} has no subscription."
        )

    pro_plan = get_plan_by_code(
        db,
        "pro",
    )

    if pro_plan is None:
        raise WebhookPayloadError(
            "Pro plan is not configured."
        )

    subscription.plan_id = pro_plan.id
    subscription.status = "active"
    subscription.stripe_customer_id = _required_string(
        stripe_object.get("customer"),
        "data.object.customer",
    )
    subscription.stripe_subscription_id = _required_string(
        stripe_object.get("subscription"),
        "data.object.subscription",
    )


def _handle_subscription_updated(
    db: Session,
    stripe_object: dict[str, Any],
    settings: Settings,
) -> None:
    subscription = _resolve_subscription(
        db,
        stripe_object,
    )

    price_id = _subscription_price_id(
        stripe_object
    )

    if price_id != settings.stripe_pro_price_id:
        raise WebhookPayloadError(
            f"Unknown subscription price: {price_id}."
        )

    pro_plan = get_plan_by_code(
        db,
        "pro",
    )

    if pro_plan is None:
        raise WebhookPayloadError(
            "Pro plan is not configured."
        )

    subscription.plan_id = pro_plan.id
    subscription.status = _required_string(
        stripe_object.get("status"),
        "data.object.status",
    )
    subscription.stripe_customer_id = _optional_string(
        stripe_object.get("customer")
    )
    subscription.stripe_subscription_id = _required_string(
        stripe_object.get("id"),
        "data.object.id",
    )
    subscription.current_period_start = _unix_datetime(
        stripe_object.get("current_period_start")
    )
    subscription.current_period_end = _unix_datetime(
        stripe_object.get("current_period_end")
    )


def _handle_subscription_deleted(
    db: Session,
    stripe_object: dict[str, Any],
) -> None:
    subscription = _resolve_subscription(
        db,
        stripe_object,
    )

    free_plan = get_plan_by_code(
        db,
        "free",
    )

    if free_plan is None:
        raise WebhookPayloadError(
            "Free plan is not configured."
        )

    subscription.plan_id = free_plan.id
    subscription.status = "canceled"
    subscription.stripe_customer_id = _optional_string(
        stripe_object.get("customer")
    )
    subscription.stripe_subscription_id = _required_string(
        stripe_object.get("id"),
        "data.object.id",
    )
    subscription.current_period_start = _unix_datetime(
        stripe_object.get("current_period_start")
    )
    subscription.current_period_end = _unix_datetime(
        stripe_object.get("current_period_end")
    )


def process_stripe_webhook(
    db: Session,
    payload: bytes,
    signature_header: str,
    settings: Settings,
) -> dict[str, Any]:
    verify_stripe_signature(
        payload=payload,
        signature_header=signature_header,
        secret=settings.stripe_webhook_secret,
        tolerance_seconds=(
            settings.stripe_webhook_tolerance_seconds
        ),
    )

    try:
        event = json.loads(
            payload.decode("utf-8")
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WebhookPayloadError(
            "Webhook body must contain valid JSON."
        ) from exc

    if not isinstance(event, dict):
        raise WebhookPayloadError(
            "Webhook event must be a JSON object."
        )

    event_id = _required_string(
        event.get("id"),
        "id",
    )
    event_type = _required_string(
        event.get("type"),
        "type",
    )

    if get_processed_webhook_event(
        db,
        event_id,
    ) is not None:
        return {
            "received": True,
            "event_id": event_id,
            "event_type": event_type,
            "duplicate": True,
            "ignored": event_type not in SUPPORTED_WEBHOOK_EVENTS,
        }

    ignored = event_type not in SUPPORTED_WEBHOOK_EVENTS

    try:
        if not ignored:
            stripe_object = _get_event_object(
                event
            )

            if event_type == "checkout.session.completed":
                _handle_checkout_completed(
                    db,
                    stripe_object,
                )

            elif event_type == "customer.subscription.updated":
                _handle_subscription_updated(
                    db,
                    stripe_object,
                    settings,
                )

            elif event_type == "customer.subscription.deleted":
                _handle_subscription_deleted(
                    db,
                    stripe_object,
                )

        add_processed_webhook_event(
            db,
            event_id,
            event_type,
        )

        db.flush()
        db.commit()

    except IntegrityError:
        db.rollback()

        if get_processed_webhook_event(
            db,
            event_id,
        ) is not None:
            return {
                "received": True,
                "event_id": event_id,
                "event_type": event_type,
                "duplicate": True,
                "ignored": ignored,
            }

        raise

    except Exception:
        db.rollback()
        raise

    return {
        "received": True,
        "event_id": event_id,
        "event_type": event_type,
        "duplicate": False,
        "ignored": ignored,
    }
