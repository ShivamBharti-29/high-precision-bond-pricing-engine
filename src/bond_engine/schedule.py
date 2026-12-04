from dataclasses import dataclass
from datetime import date
from typing import Tuple

from .dates import check_date, shift_months
from .errors import ValidationError

SUPPORTED_FREQUENCIES = (1, 2, 4, 12)


@dataclass(frozen=True)
class Schedule:
    previous: date          # last coupon date on or before settlement
    next: date              # first coupon date after settlement
    remaining: Tuple[date, ...]  # coupon dates after settlement, ascending, last == maturity


def months_per_period(frequency) -> int:
    if type(frequency) is not int or frequency not in SUPPORTED_FREQUENCIES:
        raise ValidationError(
            f"Unsupported coupon frequency: {frequency!r}. Supported: {SUPPORTED_FREQUENCIES}"
        )
    return 12 // frequency


def build_schedule(settlement: date, maturity: date, frequency) -> Schedule:
    check_date(settlement, "settlement")
    check_date(maturity, "maturity")
    step = months_per_period(frequency)
    if settlement >= maturity:
        raise ValidationError(f"settlement {settlement} must be before maturity {maturity}")

    remaining = []
    k = 0
    while True:
        d = shift_months(maturity, -k * step)
        if d > settlement:
            remaining.append(d)
            k += 1
        else:
            previous = d
            break
    remaining.reverse()
    return Schedule(previous=previous, next=remaining[0], remaining=tuple(remaining))
