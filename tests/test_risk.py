from dataclasses import replace
from decimal import Decimal, localcontext

import pytest

from bond_engine.cashflows import CALCULATION_CONTEXT
from bond_engine.errors import ValidationError
from bond_engine.pricing import price_from_yield
from bond_engine.risk import risk_at_yield
from bond_engine.validation import parse_bond


def make(kind, freq, y="0.06"):
    raw = {"id": "R", "type": kind, "face_value": "100", "frequency": freq,
           "maturity": "2029-01-01", "settlement": "2026-04-01",
           "day_count": "ACT/365F", "quote": {"yield": y}}
    if kind == "fixed":
        raw["coupon_rate"] = "0.05"
    return parse_bond(raw)


def dirty(bond, y):
    return price_from_yield(replace(bond, quote_value=y)).dirty_price


@pytest.mark.parametrize("kind", ["fixed", "zero"])
@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("y", ["0.03", "0.08"])
def test_duration_and_convexity_match_numerical_derivatives(kind, freq, y):
    bond = make(kind, freq, y)
    yd = Decimal(y)
    h = Decimal("0.00001")
    with localcontext(CALCULATION_CONTEXT):
        p0, up, dn = dirty(bond, yd), dirty(bond, yd + h), dirty(bond, yd - h)
        mod_num = -(up - dn) / (2 * h) / p0
        cvx_num = (up - 2 * p0 + dn) / (h * h) / p0
        r = risk_at_yield(bond, yd)
        assert abs(r.modified_duration - mod_num) < Decimal("1e-6")
        assert abs(r.convexity - cvx_num) < Decimal("1e-4")


@pytest.mark.parametrize("freq", [1, 2, 4, 12])
def test_modified_equals_macaulay_over_one_plus_y_over_f(freq):
    bond = make("fixed", freq)
    y = Decimal("0.06")
    r = risk_at_yield(bond, y)
    with localcontext(CALCULATION_CONTEXT):
        expected = r.macaulay_duration / (1 + y / Decimal(freq))
        assert abs(r.modified_duration - expected) < Decimal("1e-30")


def test_zero_coupon_macaulay_duration_is_time_to_maturity():
    bond = make("zero", 2)
    years = Decimal((bond.maturity - bond.settlement).days) / Decimal(365)
    r = risk_at_yield(bond, Decimal("0.06"))
    assert abs(r.macaulay_duration - years) < Decimal("1e-20")


def test_coupon_bond_duration_is_shorter_than_maturity():
    bond = make("fixed", 2)
    years = Decimal((bond.maturity - bond.settlement).days) / Decimal(365)
    assert risk_at_yield(bond, Decimal("0.06")).macaulay_duration < years


def test_convexity_is_positive():
    assert risk_at_yield(make("fixed", 2), Decimal("0.06")).convexity > 0


def test_non_positive_discount_base_is_rejected():
    with pytest.raises(ValidationError):
        risk_at_yield(make("fixed", 2), Decimal("-2"))
