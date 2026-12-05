**Submission Header:** Problem 1 - High-Precision Bond Pricing Engine

**Candidate Name:** Shivam Kumar Bharti

**Institution & Roll Identifier:** Vellore Institute of Technology, Andhra Pradesh (VIT-AP) | 23BCE7450

**GitHub Repository Link:** https://github.com/ShivamBharti-29/high-precision-bond-pricing-engine

**Target Commit Hash:** 8001f3ce825cfbb345f36e28a8dc17dec0828928

## 1. Problem Definition

Price fixed-rate and zero-coupon bonds deterministically and at high throughput. Given a term sheet (face value, coupon rate, frequency, maturity, settlement, day count) and exactly one quote (clean price or yield), the engine returns yield, clean and dirty price, accrued interest, Macaulay and modified duration, convexity, and yield elasticity. Correctness under adversarial inputs and bit-for-bit reproducibility outrank raw speed.

## 2. Solution Approach (with use case)

Use case: a desk prices a bond portfolio from either quoted yields or quoted clean prices, needing accrued interest and risk numbers that two machines reproduce identically. The engine is pure stdlib Python 3.12: Decimal arithmetic in a 50-digit calculation context, ACT/365F day count, coupon schedules anchored on maturity, discounting at (1 + y/f)^(f * days/365). Yields are solved from prices by a safeguarded Newton method: a bisection bracket is always maintained, Newton steps leaving it fall back to bisection, at most 200 iterations at 1e-38 tolerance. No LLM and no network on the evaluation path.

## 3. User Interface Design (CLI/JSON contract)

One CLI: bond-engine --input in.json --output out.json. Input: {"bonds": [...]} with typed fields and exactly one quote per bond. Output: results[] with sorted keys, numbers as strings (yield 8 decimals; prices, accrued, durations, convexity, elasticity 6 decimals), half-even rounding. Invalid input exits with code 2 and a stderr message, never partial output - a fail-fast contract evaluators can script against.

## 4. System Architecture & Technical Approach

src/bond_engine is ten single-responsibility modules: models (typed bond), validation (fail-fast term-sheet checks), dates, day_count, schedule (maturity-anchored coupon calendar), cashflows (post-settlement flows), pricing, yield_solver, risk (durations, convexity, elasticity), cli (parse, price, emit). Pure functions end to end; errors are typed exceptions at the boundary. Reproducibility: Docker base image pinned by digest, dependencies pinned in requirements.lock, Makefile targets (make run, make test, make local), local and Docker outputs compared by SHA256.

## 5. Invariants, Concurrency & Edge Conditions

Test-backed invariants: dirty = clean + accrued; the solver bracket always holds and returned yields satisfy -f < y <= 10; a solved yield re-prices the quote to within one 6-decimal quantum; a zero-coupon bond at 0% prices at face with null elasticity; output is byte-identical across runs. The engine is a stateless single-threaded batch processor: no shared-state concurrency hazards; determinism from no wall-clock input, fixed rounding, pinned image and lockfile. Edge cases covered by tests: leap-day maturities, 31st-of-month schedules, settlement on a coupon date (zero accrued), one day to maturity, yields from -0.02 to the 10.0 cap, malformed documents, 100-bond documents.

## 6. Empirical Benchmarks & Performance Metrics

Measured on the developer machine (Windows 11, Python 3.12, single process) with scripts/benchmark.py on a mixed sample workload: 7.3 bonds/s before optimization, 108.8 bonds/s after (1,000 bonds in 9.19 s). cProfile located the cost in per-period discounting; the optimized path was SHA256-verified identical to the pre-change baseline, local and Docker. Fresh-clone Docker verification: the one-command run prices the sample portfolio in 1.6 s, 450 in-container tests pass in 6.2 s, and the standalone 35-check conformance harness scripts/verify_engine.py (closed-form answers, independent reference, solver round-trips, byte-identical determinism, fail-fast rejections) passes against a fresh clone; hand-calculated answers in docs/REFERENCE_CASES.md.

## 7. Trade-Off Analysis & Scalability Limits

Decimal over float: roughly an order of magnitude slower, bought for exact reproducibility - the right trade for a correctness-weighted rubric. ACT/365F is the only day count; schedules are maturity-anchored and irregular first/last periods are not detected (ASSUMPTION-17). "Price elasticity of demand" is undefined in the brief; implemented as yield elasticity of price (-modified duration x yield), null at zero yield (ASSUMPTION-21), flagged as an interpretation. At 10x throughput (10,000 bonds, about 92 s) the bottleneck is the single-process discounting loop; remediation: shard the input across a process pool, each shard single-threaded to keep determinism auditable. Prices implying yields outside the solver bracket are rejected, not extrapolated.

## 8. AI Assistance Audit Log

AI used: ChatLLM assisted with drafting code, tests, and documentation; I ran and reviewed the submitted artifacts locally and in Docker. Full running log: docs/AI_AUDIT_NOTES.md. Real incidents: (1) AI-drafted round-trip tests assumed a 1e-3 yield-recovery tolerance for prices quoted at the 10.0 yield cap; 4 failed. My diagnosis: prices rounded to 6 decimals can imply yields epsilon above the cap, which the solver must (and does) refuse, and deep-discount bonds price near 0.000028 where 6-decimal rounding amplifies into a ~0.0097 yield shift. Fix: replaced those assertions with a price-quantum round-trip invariant and a cap boundary test; suite green at 450. (2) pyproject.toml was never committed; a fresh-clone pip install failed. Fixed by committing it pinned to lockfile versions.


