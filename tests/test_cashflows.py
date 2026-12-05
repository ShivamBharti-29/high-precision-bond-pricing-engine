from dataclasses import replace
from decimal import Decimal

import pytest

from bond_engine.cashflows import generate_cashflows
from bond_engine.validation import parse_bond


def make(kind, freq=2, settlement="2026-04-01"):
    raw = {"id": "C", "type": kind, "face_value": "100", "frequency": freq,
           "maturity": "2029-01-01", "settlement": settlement,
           "day_count": "ACT/365F", "quote": {"yield": "0.05"}}
    if kind == "fixed":
        raw["coupon_rate"] = "0.05"
    return parse_bond(raw)


def test_zero_coupon_has_single_flow_equal_to_face_at_maturity():
    bond = make("zero")
    flows = list(generate_cashflows(bond))
    assert len(flows) == 1
    assert flows[0].payment_date == bond.maturity
    assert flows[0].total == Decimal("100")


def test_semiannual_fixed_flow_count_from_mid_period_settlement():
    # Remaining coupons: Jul-26, Jan-27, Jul-27, Jan-28, Jul-28, Jan-29.
    assert len(list(generate_cashflows(make("fixed")))) == 6


@pytest.mark.parametrize("freq,count", [(1, 3), (4, 11), (12, 33)])
def test_flow_count_for_other_frequencies(freq, count):
    assert len(list(generate_cashflows(make("fixed", freq)))) == count


def test_dates_are_strictly_increasing_after_settlement_and_end_at_maturity():
    bond = make("fixed")
    dates = [f.payment_date for f in generate_cashflows(bond)]
    assert all(d > bond.settlement for d in dates)
    assert dates == sorted(set(dates))
    assert dates[-1] == bond.maturity


def test_only_final_flow_includes_principal():
    flows = list(generate_cashflows(make("fixed")))
    assert all(f.total < Decimal("100") for f in flows[:-1])
    assert flows[-1].total > Decimal("100")
    assert all(f.total > 0 for f in flows)

