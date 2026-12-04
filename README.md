# High-Precision Bond Pricing Engine

## Project status

Planning and setup. The engine has not yet been implemented or tested.

## Goal

Build a deterministic bond pricing engine with documented conventions,
automated tests, and a reproducible sample run.

## Initial proposed scope

- Fixed-rate bonds with regular coupon payments.
- Zero-coupon bonds.
- Clean price, dirty price, and accrued interest.
- Yield, duration, and convexity using documented definitions.
- Clear errors for invalid or unsupported inputs.

The exact day-count, schedule, settlement, and yield conventions will be
selected and documented before implementation.

## Calculation flow

1. Read the bond terms and pricing input.
2. Validate the input and check whether the instrument is supported.
3. Build the contractual payment schedule.
4. Determine the cash flows the buyer is entitled to receive.
5. Calculate accrued interest using the selected convention.
6. Calculate price from yield, or solve yield from price.
7. Calculate duration and convexity using documented definitions.
8. Return the result with its units and conventions, or a clear error.

## Verification flow

1. Test date, schedule, and cash-flow calculations.
2. Test pricing and yield-solving invariants.
3. Compare selected cases with independent references.
4. Check risk measures against numerical sensitivity calculations.
5. Run the sample end to end.
6. Measure performance and document the test environment.

No correctness or performance claim will be made without verification.

## Open question

The challenge mentions price elasticity of demand but does not define
the demand model or required data in the information available to us.
It will not be represented as bond duration or silently invented.

## Run instructions

To be added after the implementation and one-command workflow are tested.