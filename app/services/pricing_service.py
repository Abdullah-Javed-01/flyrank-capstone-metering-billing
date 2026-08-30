from app.core.config import Settings
from app.schemas.metering import GenerateRequest


def calculate_cost_micro_units(
    request: GenerateRequest,
    settings: Settings,
) -> int:
    if request.usage_type == "api_call":
        return settings.pricing_api_call_micro_units

    return (
        request.input_tokens
        * settings.pricing_input_token_micro_units
        + request.cached_input_tokens
        * settings.pricing_cached_input_token_micro_units
        + request.output_tokens
        * settings.pricing_output_token_micro_units
        + request.reasoning_tokens
        * settings.pricing_output_token_micro_units
    )
