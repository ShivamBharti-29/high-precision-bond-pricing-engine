import json
import re
from datetime import date
from decimal import Decimal
from typing import Any, Tuple

from .day_count import SUPPORTED_CONVENTIONS
from .errors import ValidationError
from .models import CLEAN_PRICE, FIXED, YIELD, ZERO, Bond
from .schedule import SUPPORTED_FREQUENCIES

MAX_YIELD = Decimal("10")      # 1000% annual, a sanity bound
MAX_TERM_DAYS = 36600          # about 100 years
MAX_ID_LENGTH = 64

_DECIMAL_RE = re.compile(r"-?[0-9]{1,18}(\.[0-9]{1,18})?")
_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

_ALLOWED_KEYS = frozenset({
    "id", "type", "face_value", "coupon_rate", "frequency",
    "maturity", "settlement", "day_count", "quote",
})
_REQUIRED_COMMON = (
    "id", "type", "face_value", "frequency", "maturity", "settlement", "day_count", "quote",
)


# ---------- JSON text ----------

def _reject_float(text):
    raise ValidationError(f"JSON numbers with a fraction or exponent are not allowed: {text}. Use a string.")


def _reject_constant(text):
    raise ValidationError(f"JSON constant not allowed: {text}")


def _no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValidationError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


def parse_json_text(text) -> Any:
    if type(text) is not str:
        raise ValidationError(f"JSON input must be str, got {type(text).__name__}")
    try:
        return json.loads(
            text,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
            object_pairs_hook=_no_duplicate_keys,
        )
    except (ValueError, RecursionError) as exc:
        raise ValidationError(f"invalid JSON: {exc}") from exc


# ---------- scalar parsers ----------

def parse_decimal(value, name: str) -> Decimal:
    if type(value) is not str:
        raise ValidationError(f"{name} must be a string like '0.05', got {type(value).__name__}")
    if _DECIMAL_RE.fullmatch(value) is None:
        raise ValidationError(f"{name} is not a plain decimal string: {value!r}")
    return Decimal(value)


def parse_date(value, name: str) -> date:
    if type(value) is not str:
        raise ValidationError(f"{name} must be a 'YYYY-MM-DD' string, got {type(value).__name__}")
    if _DATE_RE.fullmatch(value) is None:
        raise ValidationError(f"{name} must match YYYY-MM-DD: {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"{name} is not a real date: {value!r}") from exc


def parse_frequency(value) -> int:
    if type(value) is not int or value not in SUPPORTED_FREQUENCIES:
        raise ValidationError(f"frequency must be one of {SUPPORTED_FREQUENCIES}, got {value!r}")
    return value


def _parse_id(value) -> str:
    if type(value) is not str:
        raise ValidationError("id must be a string")
    if value == "" or value != value.strip():
        raise ValidationError("id must be non-empty with no leading or trailing whitespace")
    if len(value) > MAX_ID_LENGTH:
        raise ValidationError(f"id longer than {MAX_ID_LENGTH} characters")
    return value


def _parse_quote(quote, frequency: int):
    if type(quote) is not dict or len(quote) != 1:
        raise ValidationError("quote must be an object with exactly one of 'clean_price' or 'yield'")
    ((key, raw),) = quote.items()
    if key == CLEAN_PRICE:
        value = parse_decimal(raw, "quote.clean_price")
        if value <= 0:
            raise ValidationError("quote.clean_price must be > 0")
    elif key == YIELD:
        value = parse_decimal(raw, "quote.yield")
        if not (-Decimal(frequency) < value <= MAX_YIELD):
            raise ValidationError(f"quote.yield must be > -{frequency} and <= {MAX_YIELD}")
    else:
        raise ValidationError(f"unknown quote type: {key!r}")
    return key, value


# ---------- bond and document ----------

def parse_bond(raw) -> Bond:
    if type(raw) is not dict:
        raise ValidationError("bond must be a JSON object")
    unknown = set(raw) - _ALLOWED_KEYS
    if unknown:
        raise ValidationError(f"unknown field(s): {sorted(map(repr, unknown))}")
    if "type" not in raw:
        raise ValidationError("missing field: 'type'")
    kind = raw["type"]
    if kind not in (FIXED, ZERO):
        raise ValidationError(f"type must be 'fixed' or 'zero', got {kind!r}")

    required = _REQUIRED_COMMON + (("coupon_rate",) if kind == FIXED else ())
    missing = [k for k in required if k not in raw]
    if missing:
        raise ValidationError(f"missing field(s): {missing}")
    if kind == ZERO and "coupon_rate" in raw:
        raise ValidationError("zero-coupon bond must not have 'coupon_rate'")

    bond_id = _parse_id(raw["id"])
    face_value = parse_decimal(raw["face_value"], "face_value")
    if face_value <= 0:
        raise ValidationError("face_value must be > 0")

    if kind == FIXED:
        coupon_rate = parse_decimal(raw["coupon_rate"], "coupon_rate")
        if not (0 <= coupon_rate <= 1):
            raise ValidationError("coupon_rate must be between 0 and 1 (a fraction, 0.05 = 5%)")
    else:
        coupon_rate = Decimal(0)

    frequency = parse_frequency(raw["frequency"])
    maturity = parse_date(raw["maturity"], "maturity")
    settlement = parse_date(raw["settlement"], "settlement")
    if settlement >= maturity:
        raise ValidationError("settlement must be before maturity")
    if (maturity - settlement).days > MAX_TERM_DAYS:
        raise ValidationError(f"term exceeds {MAX_TERM_DAYS} days")

    day_count = raw["day_count"]
    if type(day_count) is not str or day_count not in SUPPORTED_CONVENTIONS:
        raise ValidationError(f"unsupported day_count: {day_count!r}. Supported: {SUPPORTED_CONVENTIONS}")

    quote_type, quote_value = _parse_quote(raw["quote"], frequency)

    return Bond(
        id=bond_id, kind=kind, face_value=face_value, coupon_rate=coupon_rate,
        frequency=frequency, maturity=maturity, settlement=settlement,
        day_count=day_count, quote_type=quote_type, quote_value=quote_value,
    )


def parse_document(doc) -> Tuple[Bond, ...]:
    if type(doc) is not dict:
        raise ValidationError("document must be a JSON object")
    if set(doc) != {"bonds"}:
        raise ValidationError("document must contain exactly one key: 'bonds'")
    raw_bonds = doc["bonds"]
    if type(raw_bonds) is not list or not raw_bonds:
        raise ValidationError("'bonds' must be a non-empty list")

    seen = set()
    out = []
    for index, raw in enumerate(raw_bonds):
        try:
            bond = parse_bond(raw)
        except ValidationError as exc:
            ident = raw.get("id") if type(raw) is dict else None
            raise ValidationError(f"bonds[{index}] (id={ident!r}): {exc}") from exc
        if bond.id in seen:
            raise ValidationError(f"bonds[{index}] (id={bond.id!r}): duplicate id")
        seen.add(bond.id)
        out.append(bond)
    return tuple(out)
