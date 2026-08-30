from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


AuditJobStatus = Literal[
    "pending",
    "running",
    "done",
    "failed",
]


class UsageAuditJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulate_failure: bool = False


class UsageAuditJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    status: AuditJobStatus
    attempts: int
    max_attempts: int
    simulate_failure: bool
    result_json: dict[str, Any] | None
    last_error: str | None
    next_attempt_at: datetime
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
