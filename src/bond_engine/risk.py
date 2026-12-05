from dataclasses import dataclass
from decimal import Decimal, localcontext

from .cashflows import CALCULATION_CONTEXT, generate_cashflows
from .errors import ValidationError
from .models import Bond


@dataclass(frozen=True)
class RiskResult:
    macaulay_duration: Decimal   # years
    modified_duration: Decimal   # years
    convexity: Decimal           # years squared


def risk_at_yield(bond: Bond, y: Decimal) -> RiskResult:
    f = Decimal(bond.frequency)
    with localcontext(CALCULATION_CONTEXT):
        base = Decimal(1) + y / f
        if base <= 0:
            raise ValidationError("yield produces a non-positive discount base")

        dirty = Decimal(0)
        weighted_t = Decimal(0)
        weighted_cx = Decimal(0)
        for flow in generate_cashflows(bond):
            t = Decimal((flow.payment_date - bond.settlement).days) / Decimal(365)
            pv = flow.total / (base ** (f * t))
            dirty += pv
            weighted_t += pv * t
            weighted_cx += pv * t * (t + 1 / f)

        macaulay = weighted_t / dirty
        return RiskResult(
            macaulay_duration=macaulay,
            modified_duration=macaulay / base,
            convexity=weighted_cx / (base * base) / dirty,
        )


def yield_elasticity(modified_duration: Decimal, y: Decimal):
    """Yield elasticity of price: (dP/P) / (dy/y) = -modified_duration * y.

    Undefined (None) when the yield is exactly 0.
    """
    if y == 0:
        return None
    with localcontext(CALCULATION_CONTEXT):
        return -modified_duration * y
