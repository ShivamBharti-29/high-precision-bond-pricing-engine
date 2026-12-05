from dataclasses import replace
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
import argparse
import json
import sys
from pathlib import Path

from .cashflows import CALCULATION_CONTEXT
from .errors import BondEngineError
from .models import CLEAN_PRICE, YIELD, Bond
from .pricing import price_from_yield
from .risk import risk_at_yield, yield_elasticity
from .validation import parse_document, parse_json_text
from .yield_solver import solve_yield

PRICE_PLACES = Decimal("0.000001")
YIELD_PLACES = Decimal("0.00000001")


def _fmt(value: Decimal, places: Decimal) -> str:
    with localcontext(CALCULATION_CONTEXT):
        q = value.quantize(places, rounding=ROUND_HALF_EVEN)
        if q == 0:
            q = abs(q)  # avoid "-0.000000"
        return format(q, "f")


def _elasticity_text(r, y):
    e = yield_elasticity(r.modified_duration, y)
    return None if e is None else _fmt(e, PRICE_PLACES)


def price_bond(bond: Bond) -> dict:
    y = solve_yield(bond) if bond.quote_type == CLEAN_PRICE else bond.quote_value
    priced = replace(bond, quote_type=YIELD, quote_value=y)
    p = price_from_yield(priced)
    r = risk_at_yield(priced, y)
    return {
        "id": bond.id,
        "yield": _fmt(y, YIELD_PLACES),
        "dirty_price": _fmt(p.dirty_price, PRICE_PLACES),
        "accrued_interest": _fmt(p.accrued_interest, PRICE_PLACES),
        "clean_price": _fmt(p.clean_price, PRICE_PLACES),
        "macaulay_duration": _fmt(r.macaulay_duration, PRICE_PLACES),
        "modified_duration": _fmt(r.modified_duration, PRICE_PLACES),
        "convexity": _fmt(r.convexity, PRICE_PLACES),
        "yield_elasticity": _elasticity_text(r, y),
    }


def run(text: str) -> str:
    bonds = parse_document(parse_json_text(text))
    results = [price_bond(b) for b in bonds]
    return json.dumps({"results": results}, indent=2, sort_keys=True) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="bond_engine")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        text = Path(args.input).read_text(encoding="utf-8-sig")
        out = run(text)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 2
    except BondEngineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ArithmeticError as exc:
        print(f"error: numeric failure: {exc!r}", file=sys.stderr)
        return 2

    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(out.encode("utf-8"))
    for r in json.loads(out)["results"]:
        print(f"{r['id']:<16} yield={r['yield']} clean={r['clean_price']} "
              f"dirty={r['dirty_price']} modDur={r['modified_duration']}")
    return 0
