from datetime import date
from decimal import Decimal

from .errors import ValidationError

ACT_365F = "ACT/365F"
SUPPORTED_CONVENTIONS = (ACT_365F,)


def _check_date(value, name: str) -> None:
    # datetime is a subclass of date, so test the exact type.
    if type(value) is not date:
        raise ValidationError(f"{name} must be a datetime.date, got {type(value).__name__}")


def days_between(start: date, end: date) -> int:
    _check_date(start, "start")
    _check_date(end, "end")
    if end < start:
        raise ValidationError(f"end {end} is before start {start}")
    return (end - start).days


def year_fraction(start: date, end: date, convention) -> Decimal:
    if convention not in SUPPORTED_CONVENTIONS:
        raise ValidationError(
            f"Unsupported day-count convention: {convention!r}. Supported: {SUPPORTED_CONVENTIONS}"
        )
    return Decimal(days_between(start, end)) / Decimal(365)
