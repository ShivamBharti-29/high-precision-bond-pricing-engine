from datetime import date, datetime

import pytest

from bond_engine.dates import is_last_day_of_month, last_day_of_month, shift_months
from bond_engine.errors import ValidationError


@pytest.mark.parametrize("year,month,expected", [
    (2026, 2, 28), (2024, 2, 29), (1900, 2, 28), (2000, 2, 29), (2026, 12, 31), (2026, 4, 30),
])
def test_last_day_of_month(year, month, expected):
    assert last_day_of_month(year, month) == expected


def test_is_last_day_of_month():
    assert is_last_day_of_month(date(2026, 2, 28))
    assert not is_last_day_of_month(date(2024, 2, 28))
    assert is_last_day_of_month(date(2024, 2, 29))


@pytest.mark.parametrize("anchor,months,expected", [
    (date(2026, 1, 31), 1, date(2026, 2, 28)),
    (date(2024, 1, 31), 1, date(2024, 2, 29)),
    (date(2026, 1, 30), 1, date(2026, 2, 28)),    # not month-end: day kept, clamped
    (date(2026, 8, 30), -6, date(2026, 2, 28)),
    (date(2026, 8, 30), -12, date(2025, 8, 30)),  # computed from anchor, no drift
    (date(2026, 2, 28), -6, date(2025, 8, 31)),   # month-end anchor stays month-end
    (date(2024, 2, 29), -6, date(2023, 8, 31)),
    (date(2026, 4, 30), -1, date(2026, 3, 31)),   # documents the month-end assumption
    (date(2026, 6, 15), 0, date(2026, 6, 15)),
    (date(2026, 12, 15), 1, date(2027, 1, 15)),
    (date(2026, 1, 15), -1, date(2025, 12, 15)),
])
def test_shift_months(anchor, months, expected):
    assert shift_months(anchor, months) == expected


def test_shift_out_of_range_rejected():
    with pytest.raises(ValidationError):
        shift_months(date(2026, 1, 1), -12 * 3000)
    with pytest.raises(ValidationError):
        shift_months(date(2026, 1, 1), 12 * 9000)


@pytest.mark.parametrize("months", [1.0, "1", None, True])
def test_non_int_months_rejected(months):
    with pytest.raises(ValidationError):
        shift_months(date(2026, 1, 1), months)


def test_datetime_anchor_rejected():
    with pytest.raises(ValidationError):
        shift_months(datetime(2026, 1, 1), 1)
