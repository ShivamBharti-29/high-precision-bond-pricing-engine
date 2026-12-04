from datetime import date

import pytest
from hypothesis import assume, given, settings, strategies as st

from bond_engine.errors import ValidationError
from bond_engine.schedule import build_schedule, months_per_period


def test_semiannual_mid_period():
    s = build_schedule(date(2026, 9, 20), date(2030, 6, 15), 2)
    assert s.previous == date(2026, 6, 15)
    assert s.next == date(2026, 12, 15)
    assert len(s.remaining) == 8
    assert s.remaining[-1] == date(2030, 6, 15)


def test_settlement_on_coupon_date_has_previous_equal_settlement():
    s = build_schedule(date(2026, 6, 15), date(2030, 6, 15), 2)
    assert s.previous == date(2026, 6, 15)
    assert s.next == date(2026, 12, 15)
    assert len(s.remaining) == 8


def test_day_before_maturity():
    s = build_schedule(date(2030, 6, 14), date(2030, 6, 15), 2)
    assert s.previous == date(2029, 12, 15)
    assert s.remaining == (date(2030, 6, 15),)


def test_quarterly_month_end():
    s = build_schedule(date(2026, 1, 31), date(2027, 1, 31), 4)
    assert s.previous == date(2026, 1, 31)
    assert s.remaining == (
        date(2026, 4, 30), date(2026, 7, 31), date(2026, 10, 31), date(2027, 1, 31),
    )


def test_annual_and_monthly_counts():
    assert len(build_schedule(date(2026, 1, 1), date(2031, 1, 1), 1).remaining) == 5
    assert len(build_schedule(date(2026, 1, 1), date(2027, 1, 1), 12).remaining) == 12


def test_settlement_not_before_maturity_rejected():
    with pytest.raises(ValidationError):
        build_schedule(date(2030, 6, 15), date(2030, 6, 15), 2)
    with pytest.raises(ValidationError):
        build_schedule(date(2031, 1, 1), date(2030, 6, 15), 2)


@pytest.mark.parametrize("freq", [0, 3, 5, 6, 13, -1, None, True, 2.0, "2"])
def test_bad_frequency_rejected(freq):
    with pytest.raises(ValidationError):
        months_per_period(freq)


@settings(deadline=None, max_examples=200)
@given(
    settlement=st.dates(min_value=date(2000, 1, 1), max_value=date(2060, 12, 31)),
    maturity=st.dates(min_value=date(2000, 1, 1), max_value=date(2060, 12, 31)),
    frequency=st.sampled_from([1, 2, 4, 12]),
)
def test_schedule_properties(settlement, maturity, frequency):
    assume(settlement < maturity)
    s = build_schedule(settlement, maturity, frequency)
    step = 12 // frequency

    assert s.previous <= settlement < s.next
    assert s.remaining[0] == s.next
    assert s.remaining[-1] == maturity
    assert all(a < b for a, b in zip(s.remaining, s.remaining[1:]))

    chain = (s.previous,) + s.remaining
    for a, b in zip(chain, chain[1:]):
        gap = (b - a).days
        assert 28 * step <= gap <= 31 * step + 1
