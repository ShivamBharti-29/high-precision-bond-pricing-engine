
## ASSUMPTION-13: Coupon schedule (v1)
- Dates are back-generated from maturity and are NOT adjusted for weekends or holidays.
- If maturity is the last day of its month, all coupon dates are month-ends.
  Otherwise the maturity day is kept, clamped to the month length.
  Consequence: a maturity on Apr 30 is treated as month-end (previous date is Mar 31).
- Only regular periods are supported. Stub (odd first or last) periods are not supported in v1.
- Supported frequencies: 1, 2, 4, 12 coupons per year.

## ASSUMPTION-14: Yield convention (v1)
- Yield is a nominal annual rate compounded at the bond's coupon frequency.
- Zero-coupon bonds also carry a required frequency, which sets their yield compounding.

## ASSUMPTION-15: Input contract (v1)
- All decimals are JSON strings; JSON floats are rejected. Dates are strict YYYY-MM-DD.
- A quote is exactly one of clean_price (> 0) or yield (> -frequency and <= 10).
- coupon_rate is a fraction between 0 and 1. Zero-coupon bonds must omit it.
- Settlement must be before maturity; maximum term is 36600 days. These bounds are engineering choices, not challenge requirements.
- Unknown fields, duplicate JSON keys and duplicate bond ids are rejected.

## ASSUMPTION-16: Cash flows and accrual (v1)
- Coupon amount = face * annual_rate * actual_days_in_period / 365 (ACT/365F), so coupons can differ slightly between periods.
- Accrued interest = face * annual_rate * actual_days_since_previous_coupon / 365.
- Settlement on a coupon date: accrued interest is 0 and that day's payment is excluded.
- Discounting: (1 + y/f) ^ (f * days_from_settlement / 365).
- Coupon rate equal to yield does NOT necessarily give a clean price of exactly par under this model.
- Calculations use a 50-digit Decimal context. Final output rounding is not yet defined.

## ASSUMPTION-17: Schedule regularity
- The input has no issue date or first coupon date, so irregular first or last periods cannot be identified.
- The engine assumes a regular schedule anchored on maturity. Stub periods are NOT detected or rejected.

## ASSUMPTION-18: Yield solver and risk (v1)
- clean_price is quoted in the same units as face_value (face 100 means a price like 99.5).
- Yield is solved by bisection (200 fixed iterations) on [-frequency + 1e-9, 10]. Prices outside that range are rejected.
- Durations are in ACT/365F years. Modified = Macaulay / (1 + y/f).
- Convexity = sum(PV * t * (t + 1/f)) / (1 + y/f)^2 / dirty price. It is a second derivative in yield, not scaled by 1/100.

## ASSUMPTION-19: Output and CLI (v1)
- Output rounding (half-even) is applied only at the end: prices and risk 6 decimals, yield 8 decimals. Values are JSON strings.
- Clean-price quotes are solved to a yield, then re-priced; yield quotes are priced directly.
- Output is deterministic: sorted keys, UTF-8, LF line endings, no timestamps.
- Any invalid input aborts the whole run with exit code 2 and no output file (fail-fast).
- Settlement dates in the sample data are fixed; the engine never reads the wall clock.

## ASSUMPTION-20: Build reproducibility (v1)
- The Docker base image is pinned by digest (python:3.12-slim@sha256:5b5fe805...15016). This digest is the multi-arch index digest, so it resolves to the right platform image on amd64 and arm64.
- Python dependencies are installed from requirements.lock (exact versions).
- apt and OS packages are not installed, so the base image is the only OS-level input.

## ASSUMPTION-18 (amended): Yield solver algorithm
- Supersedes the earlier "200 fixed bisection iterations" wording.
- Safeguarded Newton: a bracket [lo, hi] is always kept, and any Newton step outside it is replaced by a bisection step.
- At most 200 iterations. Stops when the step size is below 1e-38 (absolute).
- Search range: lower bound -frequency + 1e-9, upper bound MAX_YIELD (10). A price outside that range raises "price is outside the solvable yield range".
- Cash flows and year fractions are computed once per solve. The 50-digit calculation context is unchanged.
- Boundary behavior is covered for zero-coupon bonds only (tests/test_solver_boundaries.py).

## ASSUMPTION-21: "Price elasticity of demand" (v1)
- The brief lists the phrase without a definition. It is read here as the yield elasticity of price: (dP/P) / (dy/y) = -modified_duration * yield.
- This is an interpretation of an ambiguous requirement, not a confirmed one.
- Reported as "yield_elasticity" (6 decimals, half-even). It is null when the yield is exactly 0, because the ratio is undefined there.
- It is derived from the unrounded modified duration, and is checked against a finite-difference estimate in tests/test_elasticity.py.
