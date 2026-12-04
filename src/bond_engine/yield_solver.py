from decimal import Decimal, localcontext

from .cashflows import CALCULATION_CONTEXT, accrued_interest, generate_cashflows
from .errors import ValidationError
from .models import CLEAN_PRICE, Bond
from .validation import MAX_YIELD

ITERATIONS = 200
TOLERANCE = Decimal("1e-38")
START_GUESS = Decimal("0.05")


def solve_yield(bond: Bond) -> Decimal:
    """Solve the annual yield that reproduces a clean-price quote.

    Safeguarded Newton: a bracket [lo, hi] is always maintained, and any
    Newton step that leaves it is replaced by a bisection step.
    """
    if bond.quote_type != CLEAN_PRICE:
        raise ValidationError("solve_yield requires a clean_price quote")

    f = Decimal(bond.frequency)

    with localcontext(CALCULATION_CONTEXT):
        target = bond.quote_value + accrued_interest(bond)
        flows = [
            (f * Decimal((fl.payment_date - bond.settlement).days) / Decimal(365), fl.total)
            for fl in generate_cashflows(bond)
        ]

        def value(y: Decimal):
            base = Decimal(1) + y / f
            total = Decimal(0)
            slope = Decimal(0)
            for periods, cash in flows:
                pv = cash / (base ** periods)
                total += pv
                slope -= periods * pv
            return total, slope / (f * base)

        lo = -f + Decimal("1e-9")
        hi = MAX_YIELD

        if target > value(lo)[0] or target < value(hi)[0]:
            raise ValidationError("price is outside the solvable yield range")

        y = START_GUESS
        for _ in range(ITERATIONS):
            price, slope = value(y)
            err = price - target
            if err > 0:
                lo = y
            else:
                hi = y
            nxt = y - err / slope if slope != 0 else lo
            if not (lo < nxt < hi):
                nxt = (lo + hi) / 2
            if abs(nxt - y) < TOLERANCE:
                return nxt
            y = nxt

        raise ValidationError("yield solver did not converge")
