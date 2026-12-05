from dataclasses import replace
from decimal import Decimal, localcontext

import pytest

from bond_engine.cashflows import CALCULATION_CONTEXT
from bond_engine.errors import ValidationError
from bond_engine.models import CLEAN_PRICE
from bond_engine.pricing import price_from_yield
from bond_engine.validation import MAX_YIELD, parse_bond
from bond_engine.yield_solver import solve_yield


def zero_bond(yield_value):
    return parse_bond({
        "id": "BOUNDARY-ZERO",
        "type": "zero",
        "face_value": "100",
        "frequency": 2,
        "maturity": "2028-01-01",
        "settlement": "2026-01-01",
        "day_count": "ACT/365F",
        "quote": {"yield": yield_value},
    })


@pytest.mark.parametrize("yield_text", [
    "-1.999999999",    # lower solver boundary
    "-1.999999998",    # just inside lower boundary
    "-0.01",
    "0",
    "0.05",            # Newton's initial guess
    "9.99999999",      # just inside upper boundary
    "10",              # upper solver boundary
])
def test_zero_coupon_yield_boundaries(yield_text):
    with localcontext(CALCULATION_CONTEXT):
        original_yield = Decimal(yield_text)
        bond = zero_bond(yield_text)

        # Construct the clean-price quote without losing Decimal precision.
        quoted_price = price_from_yield(bond).clean_price
        quoted_bond = replace(
            bond, quote_type=CLEAN_PRICE, quote_value=quoted_price
        )

        solved = solve_yield(quoted_bond)
        assert abs(solved - original_yield) < Decimal("1e-25")

        # Check the price as well as the recovered yield.
        repriced = price_from_yield(
            replace(bond, quote_value=solved)
        ).clean_price
        relative_error = abs(repriced - quoted_price) / quoted_price
        assert relative_error < Decimal("1e-25")


@pytest.mark.parametrize("yield_text", [
    "-1.9999999991",  # below the lower solver boundary
    "10.00000001",    # above the upper solver boundary
])
def test_prices_outside_solver_range_are_rejected(yield_text):
    with localcontext(CALCULATION_CONTEXT):
        # Bypass input validation: set the out-of-range yield directly.
        bond = replace(zero_bond("0.05"), quote_value=Decimal(yield_text))
        quoted_price = price_from_yield(bond).clean_price
        quoted_bond = replace(
            bond, quote_type=CLEAN_PRICE, quote_value=quoted_price
        )

        with pytest.raises(ValidationError, match="solvable yield range"):
            solve_yield(quoted_bond)

def test_expected_upper_boundary():
    assert MAX_YIELD == Decimal("10")
