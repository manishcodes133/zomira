"""The platform settings that administrators may change, and how each is validated. Unknown keys are refused."""

from decimal import Decimal

DEFAULT_COMMISSION_KEY = "default_commission_percent"
DEFAULT_COMMISSION_FALLBACK = Decimal("0.00")  # placeholder until finance confirms the rate (see docs/PRD.md)


def parse_percent(raw: str) -> Decimal:
    value = Decimal(raw).quantize(Decimal("0.01"))
    if value < 0 or value > 100:
        raise ValueError("A percentage must be between 0 and 100.")
    return value
