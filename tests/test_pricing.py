from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext

import pytest

from bond_engine.cashflows import (
    CALCULATION_CONTEXT,
    accrued_interest,
    generate_cashflows,
)
from bond_engine.errors import ValidationError
from bond_engine.models import CLEAN_PRICE
from bond_engine.pricing import price_from_yield
from bond_engine.validation import parse_bond


def fixed_bond(settlement="2026-01-01", yield_rate="0"):
    return parse_bond({
        "id": "FIXED-1",
        "type": "fixed",
        "face_value": "100",
        "coupon_rate": "0.05",
        "frequency": 2,
        "maturity": "2028-01-01",
        "settlement": settlement,
        "day_count": "ACT/365F",
        "quote": {"yield": yield_rate},
    })


def zero_bond(yield_rate="0.10"):
    return parse_bond({
        "id": "ZERO-1",
        "type": "zero",
        "face_value": "100",
        "frequency": 1,
        "maturity": "2027-01-01",
        "settlement": "2026-01-01",
        "day_count": "ACT/365F",
        "quote": {"yield": yield_rate},
    })


def test_zero_coupon_has_one_principal_payment():
    flows = generate_cashflows(zero_bond())

    assert len(flows) == 1
    assert flows[0].payment_date == date(2027, 1, 1)
    assert flows[0].coupon == Decimal("0")
    assert flows[0].principal == Decimal("100")


def test_zero_coupon_price_one_year():
    result = price_from_yield(zero_bond())

    # Independent closed-form reference: 100 / 1.10.
    with localcontext(CALCULATION_CONTEXT):
        expected = Decimal("100") / Decimal("1.10")
        assert abs(result.dirty_price - expected) < Decimal("1e-45")

    assert result.accrued_interest == Decimal(0)
    assert result.clean_price == result.dirty_price


def test_fixed_cashflows_and_final_principal():
    flows = generate_cashflows(fixed_bond())

    assert len(flows) == 4
    assert flows[0].payment_date == date(2026, 7, 1)
    assert flows[-1].payment_date == date(2028, 1, 1)
    assert all(flow.principal == 0 for flow in flows[:-1])
    assert flows[-1].principal == Decimal("100")

    # January 1 to July 1, 2026 is 181 days.
    with localcontext(CALCULATION_CONTEXT):
        expected = Decimal("100") * Decimal("0.05") * Decimal(181) / Decimal(365)
        assert flows[0].coupon == expected


def test_fixed_zero_yield_equals_sum_of_cashflows():
    result = price_from_yield(fixed_bond())

    # Two full 365-day years of ACT/365F coupons: 100 + 2 * 5.
    assert abs(result.dirty_price - Decimal("110")) < Decimal("1e-45")
    assert result.accrued_interest == Decimal(0)
    assert result.clean_price == result.dirty_price


def test_accrued_interest_mid_period():
    bond = fixed_bond(settlement="2026-04-01")

    # January 1 to April 1 is 90 days.
    with localcontext(CALCULATION_CONTEXT):
        expected = Decimal("100") * Decimal("0.05") * Decimal(90) / Decimal(365)
        assert accrued_interest(bond) == expected


def test_clean_plus_accrued_equals_dirty():
    result = price_from_yield(
        fixed_bond(settlement="2026-04-01", yield_rate="0.04")
    )

    with localcontext(CALCULATION_CONTEXT):
        assert abs(
            result.clean_price + result.accrued_interest - result.dirty_price
        ) < Decimal("1e-45")


def test_coupon_date_payment_is_excluded():
    bond = fixed_bond(settlement="2026-07-01")
    flows = generate_cashflows(bond)

    assert accrued_interest(bond) == Decimal(0)
    assert flows[0].payment_date == date(2027, 1, 1)


def test_higher_yield_lowers_dirty_price():
    low = price_from_yield(fixed_bond(yield_rate="0.02"))
    high = price_from_yield(fixed_bond(yield_rate="0.08"))

    assert high.dirty_price < low.dirty_price


def test_negative_yield_increases_zero_coupon_price():
    result = price_from_yield(zero_bond(yield_rate="-0.10"))

    assert result.dirty_price > Decimal("100")


def test_clean_price_quote_is_not_a_yield():
    bond = replace(fixed_bond(), quote_type=CLEAN_PRICE)

    with pytest.raises(ValidationError):
        price_from_yield(bond)