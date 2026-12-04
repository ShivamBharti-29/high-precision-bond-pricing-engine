from dataclasses import replace
from decimal import Decimal

import pytest

from bond_engine.errors import ValidationError
from bond_engine.models import CLEAN_PRICE, YIELD
from bond_engine.pricing import price_from_yield
from bond_engine.risk import risk_at_yield
from bond_engine.validation import parse_bond
from bond_engine.yield_solver import solve_yield


def make(kind="fixed", settlement="2026-04-01", freq=2, quote=None):
    raw = {
        "id": "T", "type": kind, "face_value": "100", "frequency": freq,
        "maturity": "2028-01-01", "settlement": settlement,
        "day_count": "ACT/365F", "quote": quote or {"yield": "0.04"},
    }
    if kind == "fixed":
        raw["coupon_rate"] = "0.05"
    return parse_bond(raw)


def test_fixed_price_matches_independent_float_reference():
    bond = make(settlement="2026-01-01", quote={"yield": "0.04"})
    # Hand-built: periods 181, 184, 181, 184 days; payment offsets 181, 365, 546, 730 days.
    cfs = [(181, 5 * 181 / 365), (365, 5 * 184 / 365),
           (546, 5 * 181 / 365), (730, 5 * 184 / 365 + 100)]
    expected = sum(cf / (1.02 ** (2 * d / 365)) for d, cf in cfs)
    assert float(price_from_yield(bond).dirty_price) == pytest.approx(expected, abs=1e-9)


def test_mid_period_clean_price_matches_float_reference():
    bond = make(settlement="2026-04-01", quote={"yield": "0.04"})
    # Offsets from 2026-04-01: Jul 1 = 91, Jan 1 2027 = 275, Jul 1 2027 = 456, Jan 1 2028 = 640.
    cfs = [(91, 5 * 181 / 365), (275, 5 * 184 / 365),
           (456, 5 * 181 / 365), (640, 5 * 184 / 365 + 100)]
    dirty = sum(cf / (1.02 ** (2 * d / 365)) for d, cf in cfs)
    accrued = 5 * 90 / 365
    result = price_from_yield(bond)
    assert float(result.dirty_price) == pytest.approx(dirty, abs=1e-9)
    assert float(result.clean_price) == pytest.approx(dirty - accrued, abs=1e-9)


@pytest.mark.parametrize("kind", ["fixed", "zero"])
@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("y", ["-0.01", "0", "0.03", "0.25"])
def test_yield_price_yield_round_trip(kind, freq, y):
    bond = make(kind=kind, freq=freq, quote={"yield": y})
    clean = price_from_yield(bond).clean_price
    back = solve_yield(replace(bond, quote_type=CLEAN_PRICE, quote_value=clean))
    assert abs(back - Decimal(y)) < Decimal("1e-30")


def test_solver_rejects_unreachable_price():
    bond = make()
    with pytest.raises(ValidationError):
        solve_yield(replace(bond, quote_type=CLEAN_PRICE, quote_value=Decimal("0.01")))
    with pytest.raises(ValidationError):
        solve_yield(replace(bond, quote_type=CLEAN_PRICE, quote_value=Decimal("1e40")))


def test_solver_requires_clean_price_quote():
    with pytest.raises(ValidationError):
        solve_yield(make())


def test_zero_coupon_duration_is_time_to_maturity():
    bond = parse_bond({
        "id": "Z", "type": "zero", "face_value": "100", "frequency": 1,
        "maturity": "2027-01-01", "settlement": "2026-01-01",
        "day_count": "ACT/365F", "quote": {"yield": "0.10"},
    })
    r = risk_at_yield(bond, Decimal("0.10"))
    assert r.macaulay_duration == Decimal(1)
    assert abs(r.modified_duration - Decimal(1) / Decimal("1.1")) < Decimal("1e-25")


@pytest.mark.parametrize("kind", ["fixed", "zero"])
@pytest.mark.parametrize("freq", [1, 2, 12])
@pytest.mark.parametrize("y", ["0.02", "0.06"])
def test_risk_matches_finite_differences(kind, freq, y):
    bond = make(kind=kind, freq=freq)
    y0, h = Decimal(y), Decimal("0.0001")

    def price(v):
        return price_from_yield(replace(bond, quote_type=YIELD, quote_value=v)).dirty_price

    p0, up, dn = price(y0), price(y0 + h), price(y0 - h)
    fd_duration = -(up - dn) / (2 * h) / p0
    fd_convexity = (up + dn - 2 * p0) / (h * h) / p0

    r = risk_at_yield(bond, y0)
    assert abs(r.modified_duration - fd_duration) < Decimal("1e-5")
    assert abs(r.convexity - fd_convexity) < Decimal("1e-4")
    assert r.macaulay_duration > r.modified_duration > 0
    assert r.convexity > 0
