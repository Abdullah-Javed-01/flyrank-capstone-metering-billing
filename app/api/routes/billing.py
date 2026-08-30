import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.billing import (
    CheckoutSessionResponse,
    StripeWebhookResponse,
)
from app.services.billing_service import (
    BillingStateError,
    BillingTenantNotFoundError,
    WebhookPayloadError,
    WebhookSignatureError,
    create_checkout_session,
    process_stripe_webhook,
)


router = APIRouter()


@router.post(
    "/billing/checkout",
    response_model=CheckoutSessionResponse,
    tags=["billing"],
)
def billing_checkout(
    db: Annotated[Session, Depends(get_db)],
    x_tenant_id: Annotated[
        str,
        Header(alias="X-Tenant-ID"),
    ],
) -> CheckoutSessionResponse:
    try:
        tenant_id = uuid.UUID(x_tenant_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="X-Tenant-ID must be a valid UUID.",
        ) from exc

    try:
        session = create_checkout_session(
            db=db,
            tenant_id=tenant_id,
            settings=get_settings(),
        )
    except BillingTenantNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except BillingStateError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return CheckoutSessionResponse.model_validate(
        session
    )


@router.post(
    "/webhooks/stripe",
    response_model=StripeWebhookResponse,
    tags=["billing"],
)
async def stripe_webhook(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> StripeWebhookResponse:
    signature_header = request.headers.get(
        "Stripe-Signature"
    )

    if not signature_header:
        raise HTTPException(
            status_code=400,
            detail="Stripe-Signature header is required.",
        )

    payload = await request.body()

    try:
        result = process_stripe_webhook(
            db=db,
            payload=payload,
            signature_header=signature_header,
            settings=get_settings(),
        )
    except (
        WebhookSignatureError,
        WebhookPayloadError,
    ) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return StripeWebhookResponse.model_validate(
        result
    )
