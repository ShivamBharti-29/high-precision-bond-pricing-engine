import json

import pytest

from bond_engine.cli import run


def one(bond):
    return json.loads(run(json.dumps({"bonds": [bond]})))["results"][0]


def zero(freq, y):
    return {"id": "Z", "type": "zero", "face_value": "1000", "frequency": freq,
            "maturity": "2027-12-04", "settlement": "2026-12-04",
            "day_count": "ACT/365F", "quote": {"yield": y}}


@pytest.mark.parametrize("freq,y,price,mod,cvx,elast", [
    (1, "0.05", 952.380952, 0.952381, 1.814059, -0.047619),
    (2, "0.06", 942.595909, 0.970874, 1.413894, -0.058252),
])
def test_one_year_zero_matches_hand_calculation(freq, y, price, mod, cvx, elast):
    r = one(zero(freq, y))
    assert float(r["dirty_price"]) == pytest.approx(price, abs=1e-6)
    assert float(r["clean_price"]) == pytest.approx(price, abs=1e-6)
    assert float(r["accrued_interest"]) == 0
    assert float(r["macaulay_duration"]) == pytest.approx(1.0, abs=1e-6)
    assert float(r["modified_duration"]) == pytest.approx(mod, abs=1e-6)
    assert float(r["convexity"]) == pytest.approx(cvx, abs=1e-6)
    assert float(r["yield_elasticity"]) == pytest.approx(elast, abs=1e-6)


def test_clean_price_quote_recovers_hand_calculated_yield():
    bond = zero(1, "0.05")
    bond["quote"] = {"clean_price": "952.380952"}
    assert float(one(bond)["yield"]) == pytest.approx(0.05, abs=1e-6)