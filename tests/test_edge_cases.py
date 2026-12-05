import json

import pytest

from bond_engine.cli import main, run
from bond_engine.errors import ValidationError


def bond(kind="fixed", freq=2, maturity="2029-01-01", settlement="2026-12-04",
         quote=None, cpn="0.05", **over):
    b = {"id": "T", "type": kind, "face_value": "100", "frequency": freq,
         "maturity": maturity, "settlement": settlement,
         "day_count": "ACT/365F", "quote": quote or {"yield": "0.05"}}
    if kind == "fixed":
        b["coupon_rate"] = cpn
    b.update(over)
    return b


def one(b):
    return json.loads(run(json.dumps({"bonds": [b]})))["results"][0]


def exit_code(b, tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps({"bonds": [b]}), encoding="utf-8")
    out = tmp_path / "out.json"
    code = main(["--input", str(src), "--output", str(out)])
    if code == 2:
        assert not out.exists()
    return code


# ---- Round trips across yield regimes ----
# y = 10 == MAX_YIELD is excluded on purpose: a price quoted at the cap rounds
# to 6 dp and can imply a yield epsilon ABOVE the cap, which the solver must
# refuse. The cap itself is covered by the dedicated boundary test below.
@pytest.mark.parametrize("kind", ["fixed", "zero"])
@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("y", ["-0.02", "0", "0.0001", "0.05", "0.5", "2", "9.99"])
def test_yield_to_price_to_yield(kind, freq, y):
    r = one(bond(kind, freq, quote={"yield": y}))
    back = one(bond(kind, freq, quote={"clean_price": r["clean_price"]}))
    # 6-dp price rounding amplifies into a visible yield shift for
    # deep-discount bonds (e.g. zero @ 9.99% monthly prices ~0.000028), so the
    # exact invariant lives at the price level: the recovered yield must
    # reproduce the quote to within one rounding quantum.
    assert abs(float(back["clean_price"]) - float(r["clean_price"])) <= 1e-6
    assert abs(float(back["yield"]) - float(y)) < 0.01


def test_price_quoted_at_yield_cap_never_yields_above_cap():
    # A 6-dp price at MAX_YIELD either round-trips within tolerance or is
    # refused with the documented range error -- never a silent yield > cap.
    r = one(bond("zero", 2, quote={"yield": "10"}))
    b = bond("zero", 2, quote={"clean_price": r["clean_price"]})
    try:
        back = one(b)
        assert float(back["yield"]) <= 10.0 + 1e-9
        assert abs(float(back["yield"]) - 10.0) < 1e-3
    except ValidationError as exc:
        assert "outside the solvable yield range" in str(exc)


# ---- Boundaries of the validation rules ----
def test_yield_exactly_ten_is_accepted(tmp_path):
    assert exit_code(bond(quote={"yield": "10"}), tmp_path) == 0


@pytest.mark.parametrize("quote", [
    {"yield": "10.01"},
    {"yield": "-2"},
    {"clean_price": "0"},
    {"clean_price": "-5"},
    {"yield": "0.05", "clean_price": "99"},
    {},
])
def test_invalid_quotes_exit_2(quote, tmp_path):
    b = bond()
    b["quote"] = quote
    assert exit_code(b, tmp_path) == 2


@pytest.mark.parametrize("over", [
    {"day_count": "30/360"},
    {"frequency": 3},
    {"frequency": 0},
    {"face_value": "0"},
    {"face_value": "-100"},
    {"maturity": "not-a-date"},
    {"maturity": "2026-02-30"},
    {"type": "floating"},
])
def test_invalid_terms_exit_2(over, tmp_path):
    assert exit_code(bond(**over), tmp_path) == 2


def test_maturity_not_after_settlement_exit_2(tmp_path):
    assert exit_code(bond(maturity="2026-12-04"), tmp_path) == 2
    assert exit_code(bond(maturity="2026-12-03"), tmp_path) == 2


# ---- Calendar edge cases ----
@pytest.mark.parametrize("maturity,freq", [
    ("2028-02-29", 12), ("2028-02-29", 4), ("2028-02-29", 2), ("2028-02-29", 1),
    ("2030-01-31", 12), ("2030-08-31", 2), ("2029-12-31", 4),
])
def test_leap_and_month_end_maturities_price_cleanly(maturity, freq):
    r = one(bond(freq=freq, maturity=maturity))
    assert float(r["dirty_price"]) > 0
    assert float(r["accrued_interest"]) >= 0
    assert float(r["clean_price"]) <= float(r["dirty_price"]) + 1e-9


def test_leap_day_settlement():
    r = one(bond(maturity="2030-02-28", settlement="2028-02-29"))
    assert float(r["dirty_price"]) > 0


def test_one_day_to_maturity_zero():
    r = one(bond("zero", 1, maturity="2026-12-05"))
    # price = face / (1 + 0.05)^(1/365)
    assert float(r["dirty_price"]) == pytest.approx(
        100 / (1.05 ** (1 / 365)), abs=1e-6)


def test_settlement_on_coupon_date_has_zero_accrued():
    # Coupons fall on Jan 1 and Jul 1 (anchored to maturity).
    r = one(bond(maturity="2029-01-01", settlement="2027-07-01"))
    assert float(r["accrued_interest"]) == 0


def test_long_maturity_30y_monthly():
    r = one(bond(freq=12, maturity="2056-12-04"))
    assert float(r["dirty_price"]) > 0
    assert 0 < float(r["modified_duration"]) < 30


# ---- Economic sanity ----
def test_higher_coupon_gives_higher_price():
    lo = one(bond(cpn="0.03"))
    hi = one(bond(cpn="0.08"))
    assert float(hi["clean_price"]) > float(lo["clean_price"])


def test_longer_maturity_gives_longer_duration():
    s = one(bond(maturity="2028-12-04"))
    l = one(bond(maturity="2036-12-04"))
    assert float(l["macaulay_duration"]) > float(s["macaulay_duration"])


def test_dirty_equals_clean_plus_accrued_within_rounding():
    r = one(bond(settlement="2027-03-17"))
    assert float(r["dirty_price"]) == pytest.approx(
        float(r["clean_price"]) + float(r["accrued_interest"]), abs=2e-6)


def test_zero_yield_zero_coupon_price_equals_face_and_null_elasticity():
    r = one(bond("zero", 1, maturity="2029-12-04", quote={"yield": "0"}))
    assert float(r["dirty_price"]) == pytest.approx(100.0, abs=1e-9)
    assert r["yield_elasticity"] is None


def test_elasticity_negative_for_positive_yield():
    assert float(one(bond())["yield_elasticity"]) < 0


# ---- Document-level behaviour ----
def test_output_is_sorted_and_deterministic():
    doc = json.dumps({"bonds": [bond(id="A"),
                                bond("zero", 1, id="B", quote={"yield": "0.04"})]})
    a, b = run(doc), run(doc)
    assert a == b
    for res in json.loads(a)["results"]:
        assert list(res) == sorted(res)


def test_result_order_matches_input_order():
    b1, b2 = bond(id="A"), bond(id="B", kind="zero", freq=1)
    out = json.loads(run(json.dumps({"bonds": [b2, b1]})))["results"]
    assert [r["id"] for r in out] == ["B", "A"]


def test_one_invalid_bond_fails_whole_document(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps({"bonds": [bond(), bond(day_count="X")]}),
                   encoding="utf-8")
    out = tmp_path / "out.json"
    assert main(["--input", str(src), "--output", str(out)]) == 2
    assert not out.exists()


@pytest.mark.parametrize("text", ["", "{", "[]", "null", '{"bonds": []}',
                                  '{"bonds": "x"}', '{"other": []}'])
def test_malformed_documents_exit_2(text, tmp_path):
    src = tmp_path / "in.json"
    src.write_text(text, encoding="utf-8")
    out = tmp_path / "out.json"
    assert main(["--input", str(src), "--output", str(out)]) == 2
    assert not out.exists()