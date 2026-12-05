
## 2026-12-04: Steps 1-3 (day-count, dates/schedule, models/validation)
- Code and tests drafted by an AI assistant (AI assistant via Abacus.AI ChatLLM Teams).
- Verified by running pytest locally; results are from the developer's machine, not the assistant.

## 2026-12-04: Step 4 (cash flows, pricing)
- Code and tests drafted by an AI assistant via Abacus.AI ChatLLM Teams.
- Observed locally by the developer: 177 passed (steps 1-3), then 187 passed in 1.42s (step 4).

## 2026-12-05: Solver optimization and boundary tests
- Code and tests drafted by an AI assistant via Abacus.AI ChatLLM Teams.
- Profile showed solve_yield took about 3.25 s of 3.29 s for 20 bonds.
- Measured by the developer (mixed sample workload): 7.3 bonds/s before, 108.8 bonds/s after (1,000 bonds, 136.78 s to 9.19 s).
- Local and Docker output hashes match: CF2835CC...0B63 (same as before the change).
- Two AI-drafted test and patch commands failed and were corrected (the validator rejected the out-of-range yield; PowerShell 5.1 rejected Set-Content -NoNewline with -Encoding).
- 10 boundary tests added. Fixed-coupon bonds at the bounds are not yet covered.
