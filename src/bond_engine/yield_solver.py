from dataclasses import replace
from decimal import Decimal, localcontext

from .cashflows import CALCULATION_CONTEXT, accrued_interest
from .errors import ValidationError
from .models import CLEAN_PRICE, YIELD, Bond
from .pricing import price_from_yield
from .validation import MAX_YIELD

ITERATIONS = 200


def solve_yield(bond: Bond) -> Decimal:
    """Solve the annual yield that reproduces a clean-price quote."""
    if bond.quote_type != CLEAN_PRICE:
        raise ValidationError("solve_yield requires a clean_price quote")

    with localcontext(CALCULATION_CONTEXT):
        target = bond.quote_value + accrued_interest(bond)
        lo = -Decimal(bond.frequency) + Decimal("1e-9")
        hi = MAX_YIELD

        def dirty(y: Decimal) -> Decimal:
            probe = replace(bond, quote_type=YIELD, quote_value=y)
            return price_from_yield(probe).dirty_price

        if target > dirty(lo) or target < dirty(hi):
            raise ValidationError("price is outside the solvable yield range")

        for _ in range(ITERATIONS):
            mid = (lo + hi) / 2
            if dirty(mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
