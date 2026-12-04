from dataclasses import dataclass
from decimal import Decimal, localcontext

from .cashflows import (
    CALCULATION_CONTEXT,
    accrued_interest,
    generate_cashflows,
)
from .errors import ValidationError
from .models import YIELD, Bond


@dataclass(frozen=True)
class PriceResult:
    dirty_price: Decimal
    accrued_interest: Decimal
    clean_price: Decimal


def price_from_yield(bond: Bond) -> PriceResult:
    """Price a validated bond whose input quote is an annual yield."""
    if bond.quote_type != YIELD:
        raise ValidationError("price_from_yield requires a yield quote")

    frequency = Decimal(bond.frequency)

    with localcontext(CALCULATION_CONTEXT):
        base = Decimal(1) + bond.quote_value / frequency
        if base <= 0:
            raise ValidationError("yield produces a non-positive discount base")

        dirty = Decimal(0)

        for flow in generate_cashflows(bond):
            days = (flow.payment_date - bond.settlement).days
            periods = frequency * Decimal(days) / Decimal(365)
            dirty += flow.total / (base ** periods)

        accrued = accrued_interest(bond)
        clean = dirty - accrued

        return PriceResult(
            dirty_price=dirty,
            accrued_interest=accrued,
            clean_price=clean,
        )