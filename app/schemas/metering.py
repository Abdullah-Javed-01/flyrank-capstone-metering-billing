from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


UsageType = Literal["api_call", "ai_tokens"]


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usage_type: UsageType
    input_tokens: int = Field(default=0, ge=0)
    cached_input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    reasoning_tokens: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_usage_shape(self):
        token_total = (
            self.input_tokens
            + self.cached_input_tokens
            + self.output_tokens
            + self.reasoning_tokens
        )

        if self.usage_type == "api_call" and token_total != 0:
            raise ValueError(
                "token counts must be zero when usage_type is api_call"
            )

        if self.usage_type == "ai_tokens" and token_total == 0:
            raise ValueError(
                "at least one token count must be greater than zero "
                "when usage_type is ai_tokens"
            )

        return self

    @property
    def metered_quantity(self) -> int:
        if self.usage_type == "api_call":
            return 1

        return (
            self.input_tokens
            + self.cached_input_tokens
            + self.output_tokens
            + self.reasoning_tokens
        )


class GenerateResponse(BaseModel):
    event_id: UUID
    tenant_id: UUID
    usage_type: UsageType
    quantity: int
    result: str
