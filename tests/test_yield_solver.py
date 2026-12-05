from dataclasses import replace
from decimal import Decimal

import pytest

from bond_engine.models import CLEAN_PRICE
from bond_engine.pricing import price_from_yield
from bond_engine.validation import parse_bond
from bond_engine.yield_solver import solve_yield


def make(kind, freq, y):
    raw = {"id": "S", "type": kind, "face_value": "100", "frequency": freq,
           "maturity": "2029-01-01", "settlement": "2026-04-01",
           "day_count": "ACT/365F", "quote": {"yield": y}}
    if kind == "fixed":
        raw["coupon_rate"] = "0.05"
    return parse_bond(raw)


def as_price_quote(bond):
    clean = price_from_yield(bond).clean_price
    return replace(bond, quote_type=CLEAN_PRICE, quote_value=clean)


@pytest.mark.parametrize("kind", ["fixed", "zero"])
@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("y", ["-0.01", "0", "0.01", "0.05", "0.12", "0.5"])
def test_round_trip_price_to_yield(kind, freq, y):
    bond = make(kind, freq, y)
    solved = solve_yield(as_price_quote(bond))
    assert abs(solved - Decimal(y)) < Decimal("1e-20")


def test_higher_clean_price_gives_lower_yield():
    low = solve_yield(as_price_quote(make("fixed", 2, "0.03")))
    high = solve_yield(as_price_quote(make("fixed", 2, "0.09")))
    assert low < high


def test_solver_is_deterministic():
    q = as_price_quote(make("fixed", 2, "0.07"))
    assert solve_yield(q) == solve_yield(q)
