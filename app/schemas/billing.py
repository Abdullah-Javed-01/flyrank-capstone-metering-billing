from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class CheckoutSessionResponse(BaseModel):
    id: str
    object: Literal["checkout.session"]
    mode: Literal["subscription"]
    provider_mode: str
    checkout_url: str
    tenant_id: UUID
    target_plan: Literal["pro"]
    price_id: str


class StripeWebhookResponse(BaseModel):
    received: bool
    event_id: str
    event_type: str
    duplicate: bool
    ignored: bool = False
