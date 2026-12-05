# High-Precision Bond Pricing Engine

Deterministic bond pricing in Python 3.12 with `Decimal` arithmetic (50-digit calculation context).
Given a bond term sheet and either a clean price or a yield, it returns yield, clean and dirty price,
accrued interest, Macaulay and modified duration, convexity, and yield elasticity.

## Run

Docker (base image pinned by digest, dependencies pinned in `requirements.lock`):

    make run

This is the same as:

    docker build -t bond-engine .
    docker run --rm -v "${PWD}/out:/app/out" bond-engine

Results go to `out/results.json`. Tests in the container:
`docker run --rm bond-engine python -m pytest -q`.

Without Docker (Python 3.12, packages from `requirements.lock`):

    make local        # or: PYTHONPATH=src python -m bond_engine --input data/sample_bonds.json --output out/results.json
    make test

The CLI exits with code 2 and a message on stderr for any invalid input (fail-fast, no partial output).

## Input

A JSON document of bonds (see `data/sample_bonds.json`). Each bond has: `id`, `type` (`fixed` or `zero`),
`face_value`, `frequency` (coupons per year, also the yield compounding frequency), `maturity`, `settlement`,
`day_count` (`ACT/365F` only), `coupon_rate` (fixed bonds, fraction: 0.05 = 5%), and `quote`:
exactly one of `{"clean_price": ...}` or `{"yield": ...}`.
Validation: `clean_price` > 0; `yield` > -frequency and <= 10.

## Output

`results[]` with sorted keys and numbers as strings: `yield` (8 decimals); prices, accrued interest,
durations, convexity and `yield_elasticity` (6 decimals). Rounding is half-even.
`yield_elasticity` is `null` when the yield is exactly 0.

## Calculation flow

1. Read and validate the bond terms and the quote.
2. Build the coupon schedule, anchored on maturity.
3. Generate cash flows after settlement (ACT/365F).
4. Accrued interest = face x rate x days since previous coupon / 365.
5. Price from yield: discount at `(1 + y/f) ^ (f x days / 365)`. Yield from clean price: Newton's method
   with a bisection safeguard (bracketed, at most 200 iterations).
6. Duration, convexity and elasticity at the solved yield.

Determinism: no wall-clock input, fixed rounding, pinned base image, pinned dependencies.

## Verification

- 450 tests (`pytest`, `hypothesis`): dates, schedules, cash flows, pricing, solver round-trips,
  solver boundaries, risk measures, elasticity, CLI and end-to-end.
- Reference cases are in `docs/REFERENCE_CASES.md`.
- Local and Docker outputs were compared by SHA256 and matched (baseline in `docs/AI_AUDIT_NOTES.md`).

## Assumptions and limits

All assumptions are in `docs/ASSUMPTIONS.md`. The main ones:
- Regular coupon schedule anchored on maturity. Irregular first or last periods are not detected (ASSUMPTION-17).
- ACT/365F is the only supported day count.
- "Price elasticity of demand" is not defined in the brief. It is read as the yield elasticity of price,
  `-modified_duration x yield` (ASSUMPTION-21). This is an interpretation, not a confirmed requirement.
- Solver boundary tests cover zero-coupon bonds only.

## Performance

Measured on the developer machine with `python scripts/benchmark.py <n>` on the mixed sample workload,
single process: 7.3 bonds/s before the solver change, 108.8 bonds/s after (1,000 bonds in 9.19 s).
Other portfolios and machines were not measured.

## AI use

Code and tests were drafted with an AI assistant and checked by running them locally and in Docker.
Failures and corrections are recorded in `docs/AI_AUDIT_NOTES.md`.
