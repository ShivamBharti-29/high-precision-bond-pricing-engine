from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext

from .errors import ValidationError
from .models import FIXED, ZERO, Bond
from .schedule import build_schedule


CALCULATION_CONTEXT = Context(prec=50, rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True)
class CashFlow:
    payment_date: date
    coupon: Decimal
    principal: Decimal

    @property
    def total(self) -> Decimal:
        with localcontext(CALCULATION_CONTEXT):
            return self.coupon + self.principal


def generate_cashflows(bond: Bond) -> tuple[CashFlow, ...]:
    """Generate payments strictly after settlement."""
    if bond.day_count != "ACT/365F":
        raise ValidationError("cash flows require ACT/365F")

    if bond.kind == ZERO:
        return (
            CashFlow(
                payment_date=bond.maturity,
                coupon=Decimal(0),
                principal=bond.face_value,
            ),
        )

    if bond.kind != FIXED:
        raise ValidationError(f"unsupported bond type: {bond.kind!r}")

    schedule = build_schedule(
        bond.settlement, bond.maturity, bond.frequency
    )
    previous = schedule.previous
    flows = []

    with localcontext(CALCULATION_CONTEXT):
        for payment_date in schedule.remaining:
            days = (payment_date - previous).days
            coupon = (
                bond.face_value
                * bond.coupon_rate
                * Decimal(days)
                / Decimal(365)
            )
            principal = (
                bond.face_value
                if payment_date == bond.maturity
                else Decimal(0)
            )
            flows.append(CashFlow(payment_date, coupon, principal))
            previous = payment_date

    return tuple(flows)


def accrued_interest(bond: Bond) -> Decimal:
    """Interest accrued since the previous coupon date."""
    if bond.day_count != "ACT/365F":
        raise ValidationError("accrued interest requires ACT/365F")

    if bond.kind == ZERO:
        return Decimal(0)

    if bond.kind != FIXED:
        raise ValidationError(f"unsupported bond type: {bond.kind!r}")

    schedule = build_schedule(
        bond.settlement, bond.maturity, bond.frequency
    )
    days = (bond.settlement - schedule.previous).days

    with localcontext(CALCULATION_CONTEXT):
        return (
            bond.face_value
            * bond.coupon_rate
            * Decimal(days)
            / Decimal(365)
        )