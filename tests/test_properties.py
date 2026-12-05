from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from bond_engine.models import CLEAN_PRICE
from bond_engine.pricing import price_from_yield
from bond_engine.risk import risk_at_yield
from bond_engine.validation import parse_bond
from bond_engine.yield_solver import solve_yield

SETTLE = date(2026, 12, 4)
PROFILE = settings(max_examples=100, deadline=None, derandomize=True)

yields = st.integers(0, 3000).map(lambda n: Decimal(n) / Decimal(10000))


def build(kind, freq, days, cpn):
    raw = {"id": "H", "type": kind, "face_value": "100", "frequency": freq,
           "maturity": (SETTLE + timedelta(days=days)).isoformat(),
           "settlement": SETTLE.isoformat(), "day_count": "ACT/365F",
           "quote": {"yield": "0.05"}}
    if kind == "fixed":
        raw["coupon_rate"] = f"{cpn / 1000:.3f}"
    return parse_bond(raw)


bonds = st.builds(
    build,
    st.sampled_from(["fixed", "zero"]),
    st.sampled_from([1, 2, 4, 12]),
    st.integers(60, 9000),
    st.integers(1, 150),
)


def at(bond, y):
    return replace(bond, quote_value=y)


@PROFILE
@given(bonds, yields, yields)
def test_dirty_price_decreases_as_yield_rises(bond, y1, y2):
    lo, hi = sorted((y1, y2))
    if lo == hi:
        return
    assert price_from_yield(at(bond, lo)).dirty_price > price_from_yield(at(bond, hi)).dirty_price


@PROFILE
@given(bonds, yields)
def test_price_to_yield_round_trip(bond, y):
    b = at(bond, y)
    clean = price_from_yield(b).clean_price
    solved = solve_yield(replace(b, quote_type=CLEAN_PRICE, quote_value=clean))
    assert abs(solved - y) < Decimal("1e-15")


@PROFILE
@given(bonds, yields)
def test_risk_measures_are_bounded(bond, y):
    r = risk_at_yield(bond, y)
    years = Decimal((bond.maturity - bond.settlement).days) / Decimal(365)
    assert 0 < r.macaulay_duration <= years + Decimal("1e-20")
    assert 0 < r.modified_duration <= r.macaulay_duration
    assert r.convexity > 0