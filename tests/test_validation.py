import copy
import json
from datetime import date
from decimal import Decimal

import pytest

from bond_engine.errors import ValidationError
from bond_engine.models import CLEAN_PRICE, FIXED, YIELD, ZERO
from bond_engine.validation import parse_bond, parse_document, parse_json_text

_DELETE = object()


def good_fixed():
    return {
        "id": "B1", "type": "fixed", "face_value": "100", "coupon_rate": "0.05",
        "frequency": 2, "maturity": "2030-06-15", "settlement": "2026-09-20",
        "day_count": "ACT/365F", "quote": {"clean_price": "99.5"},
    }


def good_zero():
    return {
        "id": "Z1", "type": "zero", "face_value": "1000",
        "frequency": 2, "maturity": "2030-06-15", "settlement": "2026-09-20",
        "day_count": "ACT/365F", "quote": {"yield": "0.04"},
    }


def mutated(base, key, value):
    b = copy.deepcopy(base)
    if value is _DELETE:
        del b[key]
    else:
        b[key] = value
    return b


# ---------- accepted ----------

def test_good_fixed_parses_exactly():
    b = parse_bond(good_fixed())
    assert b.id == "B1" and b.kind == FIXED
    assert b.face_value == Decimal("100")
    assert b.coupon_rate == Decimal("0.05")
    assert b.frequency == 2
    assert b.maturity == date(2030, 6, 15)
    assert b.settlement == date(2026, 9, 20)
    assert b.quote_type == CLEAN_PRICE and b.quote_value == Decimal("99.5")


def test_good_zero_parses():
    b = parse_bond(good_zero())
    assert b.kind == ZERO and b.coupon_rate == Decimal(0)
    assert b.quote_type == YIELD and b.quote_value == Decimal("0.04")


@pytest.mark.parametrize("freq", [1, 2, 4, 12])
def test_all_supported_frequencies_accepted(freq):
    assert parse_bond(mutated(good_fixed(), "frequency", freq)).frequency == freq


@pytest.mark.parametrize("coupon", ["0", "1", "0.000001"])
def test_coupon_boundaries_accepted(coupon):
    parse_bond(mutated(good_fixed(), "coupon_rate", coupon))


@pytest.mark.parametrize("y", ["-0.005", "0", "10", "-1.99"])
def test_yield_values_accepted(y):
    parse_bond(mutated(good_fixed(), "quote", {"yield": y}))


def test_id_max_length_accepted():
    parse_bond(mutated(good_fixed(), "id", "B" * 64))


# ---------- rejected ----------

BAD_FIELDS = (
    [("face_value", v) for v in [
        "0", "-1", 100, 100.0, "1e2", "NaN", "Infinity", " 100", "100 ", "1_000", "",
        None, True, "\u0661\u0660\u0660", "100\n", "1234567890123456789",
    ]]
    + [("coupon_rate", v) for v in ["-0.01", "1.01", 0.05, None, "5%", ""]]
    + [("frequency", v) for v in [0, 3, 2.0, "2", True, None, -2, 13]]
    + [("maturity", v) for v in [
        "2030-6-15", "20300615", "2030-02-30", "2030-W24-1", 20300615,
        "2030-06-15T00:00", "2030-06-15 ", None, "0000-01-01",
    ]]
    + [("settlement", v) for v in ["2031-01-01", "2030-06-15", "1900-01-01", "2026-9-20", None]]
    + [("day_count", v) for v in ["30/360", "act/365f", "ACT/365F ", None, ""]]
    + [("type", v) for v in ["floating", "FIXED", None, "zero ", 1]]
    + [("id", v) for v in ["", "   ", " B1", "B1 ", None, 5, "B" * 65]]
    + [("quote", v) for v in [
        {}, {"clean_price": "99", "yield": "0.05"}, {"dirty_price": "99"}, "99", None,
        {"clean_price": "0"}, {"clean_price": "-5"}, {"clean_price": 99},
        {"yield": "11"}, {"yield": "10.0001"}, {"yield": "-2"}, {"yield": 0.05},
    ]]
    + [(k, _DELETE) for k in [
        "id", "type", "face_value", "coupon_rate", "frequency",
        "maturity", "settlement", "day_count", "quote",
    ]]
)


@pytest.mark.parametrize("key,value", BAD_FIELDS)
def test_bad_field_rejected(key, value):
    with pytest.raises(ValidationError):
        parse_bond(mutated(good_fixed(), key, value))


def test_unknown_field_rejected():
    with pytest.raises(ValidationError):
        parse_bond(mutated(good_fixed(), "foo", 1))


def test_zero_with_coupon_rate_rejected():
    with pytest.raises(ValidationError):
        parse_bond(mutated(good_zero(), "coupon_rate", "0"))


@pytest.mark.parametrize("raw", [None, [], "bond", 5])
def test_non_object_bond_rejected(raw):
    with pytest.raises(ValidationError):
        parse_bond(raw)


# ---------- document ----------

def test_document_parses_in_order():
    bonds = parse_document({"bonds": [good_fixed(), good_zero()]})
    assert [b.id for b in bonds] == ["B1", "Z1"]


def test_duplicate_ids_rejected():
    with pytest.raises(ValidationError, match="duplicate"):
        parse_document({"bonds": [good_fixed(), good_fixed()]})


@pytest.mark.parametrize("doc", [
    [], None, "x", {}, {"bonds": []}, {"bonds": "x"}, {"bonds": {}},
    {"bonds": [good_fixed()], "extra": 1},
])
def test_bad_document_rejected(doc):
    with pytest.raises(ValidationError):
        parse_document(doc)


def test_error_names_bond_index_and_id():
    bad = mutated(good_fixed(), "face_value", "0")
    with pytest.raises(ValidationError, match=r"bonds\[1\].*B1"):
        parse_document({"bonds": [good_zero(), bad]})


# ---------- JSON text ----------

def test_json_roundtrip():
    text = json.dumps({"bonds": [good_fixed(), good_zero()]})
    assert len(parse_document(parse_json_text(text))) == 2


@pytest.mark.parametrize("text", [
    '{"a": 1.5}', '{"a": 1e3}', '{"a": NaN}', '{"a": Infinity}', '{"a": -Infinity}',
    '{"a": 1, "a": 2}', '{bad', '', "[" * 100000,
])
def test_bad_json_rejected(text):
    with pytest.raises(ValidationError):
        parse_json_text(text)


def test_non_str_json_input_rejected():
    with pytest.raises(ValidationError):
        parse_json_text(b'{"a": 1}')


def test_plain_json_ints_accepted():
    assert parse_json_text('{"a": 1}') == {"a": 1}
