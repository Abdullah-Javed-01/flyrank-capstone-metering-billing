from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class UsageAmounts(BaseModel):
    api_calls: int
    ai_tokens: int


class UsageSummaryResponse(BaseModel):
    tenant_id: UUID
    plan: str
    subscription_status: str
    period_start: datetime
    period_end: datetime
    usage: UsageAmounts
    limits: UsageAmounts
    remaining: UsageAmounts
    cost_micro_units: int
