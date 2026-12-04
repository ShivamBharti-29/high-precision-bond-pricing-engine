from datetime import date, datetime
from decimal import Decimal

import pytest

from bond_engine.day_count import ACT_365F, days_between, year_fraction
from bond_engine.errors import ValidationError


def test_same_day_is_zero():
    assert year_fraction(date(2026, 1, 1), date(2026, 1, 1), ACT_365F) == Decimal(0)


def test_normal_interval():
    assert days_between(date(2026, 1, 1), date(2026, 7, 1)) == 181
    assert year_fraction(date(2026, 1, 1), date(2026, 7, 1), ACT_365F) == Decimal(181) / Decimal(365)


def test_leap_year_still_uses_365_denominator():
    assert days_between(date(2023, 12, 31), date(2024, 12, 31)) == 366
    assert year_fraction(date(2023, 12, 31), date(2024, 12, 31), ACT_365F) == Decimal(366) / Decimal(365)


def test_end_before_start_rejected():
    with pytest.raises(ValidationError):
        days_between(date(2026, 2, 1), date(2026, 1, 1))


@pytest.mark.parametrize("bad", [None, "", "30/360", "ACT/ACT", "act/365f"])
def test_unsupported_or_missing_convention_rejected(bad):
    with pytest.raises(ValidationError):
        year_fraction(date(2026, 1, 1), date(2026, 2, 1), bad)


def test_datetime_rejected():
    with pytest.raises(ValidationError):
        days_between(datetime(2026, 1, 1, 10, 0), date(2026, 2, 1))


def test_non_date_rejected():
    with pytest.raises(ValidationError):
        days_between("2026-01-01", date(2026, 2, 1))
