from calendar import monthrange
from datetime import date

from .errors import ValidationError


def check_date(value, name: str) -> None:
    # datetime is a subclass of date, so test the exact type.
    if type(value) is not date:
        raise ValidationError(f"{name} must be a datetime.date, got {type(value).__name__}")


def last_day_of_month(year: int, month: int) -> int:
    return monthrange(year, month)[1]


def is_last_day_of_month(d: date) -> bool:
    return d.day == last_day_of_month(d.year, d.month)


def shift_months(anchor: date, months: int) -> date:
    """Shift anchor by a whole number of months.

    If anchor is the last day of its month, the result is the last day of the
    target month. Otherwise the day is kept, clamped to the target month length.
    """
    check_date(anchor, "anchor")
    if type(months) is not int:
        raise ValidationError(f"months must be an int, got {type(months).__name__}")
    eom = is_last_day_of_month(anchor)
    total = anchor.year * 12 + (anchor.month - 1) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    if not 1 <= year <= 9999:
        raise ValidationError("shifted date is outside the supported year range")
    last = last_day_of_month(year, month)
    day = last if eom else min(anchor.day, last)
    return date(year, month, day)
