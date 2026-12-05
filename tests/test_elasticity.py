from dataclasses import replace
from decimal import Decimal

from bond_engine.cli import price_bond
from bond_engine.pricing import price_from_yield
from bond_engine.risk import yield_elasticity
from bond_engine.validation import parse_bond


def raw(kind, y):
    r = {"id": "E", "type": kind, "face_value": "100", "frequency": 2,
         "maturity": "2029-01-01", "settlement": "2026-01-01",
         "day_count": "ACT/365F", "quote": {"yield": y}}
    if kind == "fixed":
        r["coupon_rate"] = "0.05"
    return r


def test_known_value():
    assert yield_elasticity(Decimal("2.819474"), Decimal("0.065")) == Decimal("-0.18326581")


def test_zero_yield_is_undefined():
    assert yield_elasticity(Decimal("3"), Decimal("0")) is None


def test_negative_yield_gives_positive_elasticity():
    assert yield_elasticity(Decimal("3"), Decimal("-0.01")) == Decimal("0.03")


def test_cli_output_field_and_null():
    out = price_bond(parse_bond(raw("zero", "0.065")))
    assert out["yield_elasticity"].startswith("-0.18")
    assert price_bond(parse_bond(raw("zero", "0")))["yield_elasticity"] is None


def test_matches_finite_difference_of_dirty_price():
    bond = parse_bond(raw("fixed", "0.06"))
    h = Decimal("1e-8")
    p0 = price_from_yield(bond).dirty_price
    p1 = price_from_yield(replace(bond, quote_value=Decimal("0.06") + h)).dirty_price
    numeric = (p1 - p0) / p0 / (h / Decimal("0.06"))
    exact = yield_elasticity(
        price_bond(bond) and Decimal(price_bond(bond)["modified_duration"]),
        Decimal("0.06"))
    assert abs(numeric - exact) < Decimal("1e-4")
