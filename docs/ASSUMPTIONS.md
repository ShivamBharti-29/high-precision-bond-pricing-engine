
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
