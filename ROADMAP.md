# ROADMAP

Status of each target claim against the code, followed by the build plan in
order. First audit: commit `c087c40` (2026-12-22, 48 tests, 90% coverage).
Updated 2026-12-22 after:
- Phase 0 (branch `phase-0-integrity`);
- task 1.0 (branch `task-1.0-coupon-date-nodes`);
- the P2/P3 fixes (branch `fix-p2-p3-loglinear-bills`).
The first two are green in CI on Ubuntu and Windows.
All three are merged into `main` (PR #1), where CI is green.
Task 1.1 (with 1.2) followed on branch `task-1.1-rolling-var` (merged,
PR #3), then 1.3 and 1.5 on branch `task-1.3-1.5-conditional-coverage`.
Then 1.4, 1.6, 7.0 and 7.1 (industry files) on branch
`task-1.4-1.6-real-history`. **266 tests pass.**

Planning update 2026-12-22 (no code changed):
- Phase 7 (real data from free sources), Phase 8 (front end), Phase 9
  (reports and model inventory), Phase 10 (AI) and Phase 11 (the rest of the
  product) were added. The order of work is at the start of section 3.
- Source terms are recorded in [DATA.md](DATA.md).
- New realism flags R1–R10 are in section 4, and the hosted-vs-local AI
  comparison is in section 5.
- **Out of scope:** consumer credit risk (section 6).

Legend: ✅ built & tested · 🟡 partial · ❌ missing

---

## 1. Claim-by-claim status

### Claim 1 — Multi-asset pricing & market-data validation

> Automated Python/QuantLib framework validating market data and pricing across
> bonds, equities, options, swaps, futures, computing pricing/risk measures and
> reconciling 11 cross-source rate feeds.

| Piece | Status | Evidence / gap |
|---|---|---|
| Treasury par curve loader (13 tenors) | ✅ | `market_data/providers/treasury.py`, tests mocked |
| FRED loader | ✅ | `market_data/providers/fred.py` |
| Curve quality checks (completeness, staleness, duplicates, finite, coverage, extreme moves, cross-source) | ✅ | `market_data/validation/quality.py` |
| Treasury vs FRED reconciliation, 11 tenors | ✅ | `market_data/validation/treasury_fred.py` (`TENOR_TO_FRED_SERIES`, 11 entries) — 2 sources, FRED republishes Treasury data (see section 2) |
| Persistence + lineage | ✅ | `database/` |
| Par→zero bootstrap (60 semiannual nodes) | ✅ | `analytics_engine/curves/bootstrap.py` |
| Fixed-rate bond pricing + yield, duration, convexity, DV01 | ✅ | `analytics_engine/fixed_income/bond_pricing.py` |
| QuantLib curve challenger | ✅ | `validators/benchmarking/quantlib_curve.py` (QuantLib BondHelpers, genuinely independent bootstrap; 64/64 nodes incl. 1M–4M bills) |
| QuantLib bond challenger | ✅ | Independent since 0.4: own curve from raw par quotes, own schedule; guarded by `test_challenger_independence.py`. All 4 tested bonds, on and off curve nodes, agree within $0.01 since P1–P3 were fixed |
| Equities | ❌ | — |
| Options | ❌ | — |
| Swaps | ❌ | — |
| Futures | ❌ | — |

### Claim 2 — VaR, ES, backtesting

> 3 VaR methodologies (historical, parametric, Monte Carlo with 100K simulations)
> alongside Expected Shortfall over 250-day rolling windows, statistically
> backtested with Kupiec and Christoffersen tests.

| Piece | Status | Evidence / gap |
|---|---|---|
| Historical VaR + ES | ✅ | `risk/var/historical.py` |
| Parametric VaR + ES + marginal/component VaR | ✅ | `risk/var/parametric.py` (Euler sums tested) |
| Monte Carlo VaR + ES, 100K default sims, seeded | ✅ | `risk/var/monte_carlo.py` |
| 250-day rolling window | ✅ | `risk/var/rolling.py` (1.1): all 3 methods, 99% and 97.5%, no look-ahead tested; 100% coverage |
| Rolling ES | ✅ | ES series next to VaR on every date, ES ≥ VaR tested for all 3 methods (1.2). ES itself is not backtested yet (1.7) |
| Kupiec POF | ✅ | `validators/backtesting/kupiec.py`; LR / p-value pinned to 1e-10 (0.3) |
| Christoffersen independence | ✅ | `validators/backtesting/christoffersen.py`; LR pinned to 1e-10 (0.3). Conditional coverage LR_cc in `conditional_coverage.py` (1.3) |
| Combined backtester | ✅ | `validators/backtesting/var_backtest.py`, 100% coverage (0.2) |
| Real data | ❌ | All VaR/backtest runs use synthetic i.i.d. normal returns (seed 42), now labelled (0.7). Source open (D2) |

### Claim 3 — Barra-style factor risk

| Piece | Status |
|---|---|
| Exposures (style / industry / country), cross-sectional regression, factor covariance, specific risk, variance decomposition | ❌ — `factor_models/` is empty |

### Claim 4 — Challenger benchmarking, regression, stress, CI/CD, XML, optimization

| Piece | Status | Evidence / gap |
|---|---|---|
| Independent pricing methods | 🟡 | 2 of the 8 named in D4 (curve, bond) |
| 10K–50K comparisons | ❌ | Current comparisons per run: ~60 curve nodes + ~8 bond metrics + cash flows |
| 10+ stress scenarios | ❌ | `risk/stress/` empty |
| $585 discrepancy | ✅ | $585.07 reproduced and root-caused (0.6). The independent challenger now agrees to $0.00 on that bond after P1 was fixed (1.0) |
| CI/CD | ✅ | `.github/workflows/ci.yml` (0.1); green on Ubuntu and Windows for `phase-0-integrity` (114 tests each) |
| XML-driven batch analytics | ❌ | `xml/` empty (Treasury *input* is XML, but there is no XML request layer) |
| Factor attribution (7 factors) | ❌ | — |
| Portfolio optimization | ❌ | — |

---

## 2. Decisions and corrected claims

Decisions taken 2026-12-22 on the flags raised in the first review. The
corrections were accepted. Each corrected claim below may be used only once
every piece it names is ✅ in section 1.

### Corrected claim wording (target)

**Claim 1.** Built an automated Python/QuantLib framework validating market
data and pricing for bonds, equities, European options, interest-rate swaps
and futures. It computes pricing and risk measures and reconciles Treasury par
yields across 11 tenors between Treasury.gov and FRED. Validated on public
and labelled synthetic data.

**Claim 2.** Implemented 3 VaR methodologies (historical, parametric, and
Monte Carlo with 100K simulations) with Expected Shortfall, estimated on
250-day rolling windows. VaR is backtested for exception frequency (Kupiec)
and independence (Christoffersen) on *[real equity returns, source TBD (D2) |
labelled synthetic returns]*.

**Claim 3.** Implemented a multi-factor risk attribution module modelled on
Barra-style cross-sectional methodology with 7 factors: style (size, value,
momentum), industry (technology, financials) and country (US, non-US). It
decomposes portfolio variance into systematic and specific risk, validated on
a labelled synthetic universe with known true factors.

**Claim 4.** Developed a challenger-benchmarking and regression-testing suite
comparing outputs against 5+ independent pricing methods (listed below)
across ≥10K parameterized comparisons and 10+ stress scenarios. It reproduced
and root-caused a $585.07 bond pricing discrepancy (30/360 vs ACT/ACT coupon
day count) in a regression test. The suite runs in CI with XML-driven batch
analytics for 7-factor risk attribution and portfolio optimization.
*Allowed since the P2/P3 fixes:* "…and root-caused three further
curve-convention discrepancies (time axis, interpolation, short-end inputs;
up to $106.46), bringing the independent challenger to agreement within $0.01
on all tested bonds." This covers 4 bonds on one real and one synthetic
curve; a larger grid is Phase 3.

### D1. The $585 bond — reproduced (task 0.6 ✅)

Terms from `scripts/validate_bond_quantlib.py`: 1,000,000 face, 5%
semiannual, 5 years, issued on the curve date. The inferred curve
(Treasury, 2026-08-31) was **verified**: the primary prices the bond at
exactly $1,022,556.74. The historical challenger set-up (QuantLib, 30/360
Bond Basis coupons, discounted on the primary's discount factors) gives
$1,023,141.81, a gap of **$585.07**, with +$416.67 coupons on the 28-Feb→31-Aug
periods. Every QuantLib 30/360 variant was tried, with no input tuning; Bond
Basis/ISMA and NASD reproduce it. ACT/ACT (ISMA) closes it to $0.00.
Pinned in `tests/unit/test_bond_discrepancy_regression.py`.

That historical $0 relied on the challenger reusing the primary's discount
factors. The now-independent challenger first showed a $106.46 gap (finding
P1). Since the P1 fix both models price the bond at $1,022,663.20. The
regression test rebuilds the pre-fix nominal-grid curve to keep reproducing
the historical numbers.

### D2. Equity price source — OPEN

Tiingo's free (Starter) plan was checked on 2026-12-22 against its Terms of
Service (last updated 2026-12-03) and pricing page. **It does not allow this
project's use:**
- §1.6(a) forbids retaining Tiingo data "in any persistent or durable
  storage", local disk included, so we can't keep test fixtures or a cache.
- The licence is "Internal Use Only".
- §1.4(h) bars publishing analysis of Tiingo data beyond narrowly defined
  derived statistics.
The paid Power plan ($30/month) is still "internal purposes", which may
conflict with a public README.

(§1.6–1.7 were partly read from a summary of the long terms page; re-check
before relying on them.)

Options to decide: (a) ask Tiingo in writing; (b) Power plan, with results
kept out of the README; (c) another source, after checking its terms the
same way. Phase 1 runs on labelled synthetic data until this is decided.

**Update (planning, 2026-12-22):** real returns for VaR no longer need a
stock-price vendor. The Ken French daily industry portfolios (task 7.1)
allow published summary statistics and charts, but not redistribution (see
DATA.md). **Single-stock prices are still open.** They are needed only for
the real-data factor model (4.6) and for book-to-price in 7.8.

### D3. Factor model — 7 factors, synthetic first

Labelled synthetic cross-section first. The factors are size, value,
momentum (style; standardized exposures), technology, financials (industry;
0/1 dummies, other stocks in neither), and US, non-US (country; 0/1 dummies,
exactly one per stock). No separate market intercept: the two country dummies
sum to 1 and span the market, so an intercept would be collinear. Country
is kept.

### D4. "5+ independent pricing methods" — named

Each challenger shares no pricing code with the primary (guarded by
`tests/unit/test_challenger_independence.py`).

| # | Method | Challenges | What it checks | Status |
|---|---|---|---|---|
| 1 | QuantLib par-curve bootstrap (`PiecewiseLogLinearDiscount` on BondHelpers) | primary par→zero bootstrap | node dates, discount factors and zero rates at 64 nodes (bills included); helper repricing | ✅ |
| 2 | QuantLib fixed-rate bond on its own curve and schedule | primary bond pricer | coupon schedule and amounts, full-chain dirty price, yield / duration / convexity / DV01 at a common price | ✅ (agreement on and off nodes) |
| 3 | QuantLib `AnalyticEuropeanEngine` | primary Black-Scholes | closed-form price and Greeks implemented independently | Phase 3.2 |
| 4 | QuantLib `FdBlackScholesVanillaEngine` (finite-difference PDE) | primary Black-Scholes | the price solves the BS PDE (different numerical method); grid-error-bounded tolerance | Phase 3.2 |
| 5 | Own CRR binomial tree (written from scratch) | primary Black-Scholes and QuantLib binomial | lattice convergence to the closed form at O(1/N) | Phase 3.2 |
| 6 | Own Monte Carlo (risk-neutral GBM, antithetic) | primary Black-Scholes | the price as a discounted expectation; tolerance = k × standard error | Phase 3.2 |
| 7 | QuantLib `VanillaSwap` + `DiscountingSwapEngine` | primary swap pricer | NPV, par rate, PV01 | Phase 3.3 |
| 8 | Finite-difference bump-and-reprice | analytic Greeks, bond DV01, swap PV01 | sensitivities against central differences; step-size-derived tolerance | Phase 2.4 |

Model-free identities (put-call parity, par bond = 100) are extra checks and
are not counted as methods.

### Other accepted corrections (from the first review)

- "11 cross-source rate feeds" → 11 tenors, 2 sources. FRED `DGS*` series
  republish Treasury data, so this is a pipeline-consistency check.
- Kupiec/Christoffersen test **VaR**, not ES. Christoffersen tests
  **independence** (clustering), not "stability".
- Results on synthetic data are labelled as synthetic.
- "10K+ comparisons" counts only when the runner reports the number and every
  tolerance is justified.
- Monte Carlo VaR under normal + linear assumptions equals parametric VaR
  analytically. It is presented as a convergence check until fat tails or
  full revaluation are added (6.2).

### Findings register

**P1 (FIXED in task 1.0, primary model): time-axis mismatch between the
bootstrap and the pricer.** `ParCurveBootstrapper` put node *k* on a nominal
grid (t = k/2 years), but `BondAnalyticsEngine` read the curve at
t = days/365. On a flat 4.75% par curve the correct coupon-date factor is
1.02375^−k, but the primary used 1.02375^(−2·days/365). Gap on the README
bond: $102.32 (synthetic flat curve), $106.46 (real 2026-08-31 curve).

*Fix:* option (a). Nodes now sit on the actual coupon dates
(curve date + 6k months, month end preserved) at ACT/365 time. Discount
factors are unchanged, still solved per coupon period. Quotes at or below 6M
keep their nominal discount factor, placed at the actual date. Zero rates are
now semiannual on the ACT/365 axis. The QuantLib curve challenger reports its
zero rates on the same basis, measured with QuantLib's own `Actual365Fixed`,
and the curve validator now checks that node dates match.

| Bond (5%, 1,000,000 face, valued on curve date) | Gap before | Gap after |
|---|---:|---:|
| README bond, 2026-08-31 → 2031-08-31, real curve | +$106.46 | $0.00 |
| Same terms, 2026-09-01, synthetic flat 4.75% curve | +$102.32 | $0.00 |
| Seasoned 2025-03-15 → 2030-03-15, real curve | −$55.70 | −$10.81 |
| Seasoned 2021-11-15 → 2031-11-15, real curve | +$31.33 | −$55.08 |

The primary's price for the README bond moved from $1,022,556.74 to
$1,022,663.20. The last row got larger: before the fix, the time-axis error
(+) partly cancelled the interpolation difference (−).

**P2 (FIXED, convention adopted): interpolation between nodes.** The primary
interpolated zero rates linearly in ACT/365 time, while the challenger
(QuantLib `PiecewiseLogLinearDiscount`) interpolates log discount factors.
For every off-node flow from 6M on, log-linear interpolation of the primary's
own nodes reproduced the challenger factor to 1e-12: −$9.61 and −$48.84 of
the two off-node gaps.
*Fix:* log-linear discount interpolation is now the documented convention.
`ZeroRateCurve` interpolates log DF linearly in time from DF(0) = 1, i.e.
piecewise-constant forwards. The challenger gets the same scheme from
QuantLib's own `PiecewiseLogLinearDiscount`, with no primary code. The old
scheme survives as `interpolation="linear_zero"`, used only by the $585
regression test to rebuild the historical curve.

**P3 (FIXED): short end before 6M.** The primary used the 1M–4M bill quotes
as nodes, but the challenger's curve started at its 6M anchor. That was −$1.20
and −$6.24 of the off-node gaps, on the first coupons.
*Fix:* the challenger reads the same raw bill quotes with its own code and
fits zero-coupon `BondHelper`s at DF = (1 + r/2)^(−2m), the stated
zero-equivalent assumption, built independently. The curve validator now
compares all 64 nodes, bills included.

| Bond (5%, 1,000,000 face) | Before P1 fix | After P1 (1.0) | After P2 + P3 |
|---|---:|---:|---:|
| README bond, 2026-08-31 → 2031-08-31, real curve | +$106.46 | $0.00 | $0.00 |
| 2026-09-01 → 2031-09-01, synthetic flat 4.75% | +$102.32 | $0.00 | $0.00 |
| Seasoned 2025-03-15 → 2030-03-15, real curve | −$55.70 | −$10.81 | $0.00 |
| Seasoned 2021-11-15 → 2031-11-15, real curve | +$31.33 | −$55.08 | $0.00 |

The residuals after the fixes are at most $1.05e-9, which is floating point
and QuantLib's 1e-12 bootstrap accuracy. No tolerance was changed.

---

## 3. Build plan (in order)

Each task is small and ends with its tests passing. Rules in
[CLAUDE.md](CLAUDE.md) apply to every task, including the data rules (DATA.md)
and the AI rules.

**Order of work.** Phase numbers are labels, not the order. Work goes:

1. **Core** (claims 1–4, plus real data):
   - Phase 1 tasks 1.1–1.5;
   - Phase 7 data foundation 7.0, 7.1, 7.3;
   - then 1.6 and 1.7;
   - Phase 2, with 7.4 (FX) alongside 2.5–2.7;
   - Phase 3, with 7.7 (crisis replay) after 3.4 and 7.6 (swap reality
     check) after 2.5 and 7.5;
   - Phase 4, with 7.8 before 4.6;
   - Phase 5.
2. **Front end:** Phase 8 (curves, bond check, VaR backtest first).
3. **Reports and model inventory:** Phase 9.
4. **AI:** Phase 10, as an optional layer.
5. **The rest:** Phase 11 (what-if, monitoring, data quality, limits and
   alerts, change tracking, P&L explain, counterparty exposure, Docker),
   then the Phase 6 extras.

A task may start only when every task in its *Depends on* line is done.

### Phase 0 — Integrity and plumbing (before any new features)

**Status (2026-12-22):**
- 0.2–0.8 are done.
- 0.1 is written but not yet seen running on GitHub: it needs the branch
  pushed, then a green run and a deliberate red one.
- 0.4 deviates from its original wording, on purpose. Instead of reading
  the primary's zero points, the challenger bootstraps its own curve from
  the raw par quotes, so it reuses no primary curve at all (owner
  decision). Its full-chain price comparison now FAILS at the unchanged
  $0.01 tolerance. That gap is explained as finding P1, not tolerated.
- 0.8 also added tests backing the README figures that lacked one: 13
  tenors, 60 nodes, 60/60 on the real curve, 100K default simulations.

**0.1 CI workflow.** GitHub Actions on push/PR: Python 3.12, install
requirements, run pytest with coverage.
*Done when:* `.github/workflows/ci.yml` exists, a pushed branch shows a green
run, and a deliberately failing test turns it red.

**0.2 Test the combined backtester.** Tests for `VaRBacktester.run` and
`overall_passed` (both pass and fail cases).
*Done when:* `var_backtest.py` coverage ≥ 95%.

**0.3 Known-answer tests for Kupiec and Christoffersen.** Assert the LR
statistic and p-value against hand-derived closed-form values (computed
independently in the test), including edge cases 0 exceptions, all
exceptions, and no `1→1` transitions.
*Done when:* LR and p-values are asserted to 1e-10 and the edge cases are covered.

**0.4 Make the bond challenger independent.** `quantlib_bond.py` stops calling
`ZeroRateCurve.discount_factor()` and `FixedRateBond.cash_flows()`. It builds
its own QuantLib `ZeroCurve` from the raw zero points (stating the
interpolation it uses) and its own schedule from term-sheet fields.
*Done when:* the challenger only reads data fields from primary objects; the
existing bond benchmark tests pass at **unchanged** tolerances (any new
discrepancy is investigated and explained, not tolerated); and the docstring
lists the remaining shared assumptions.

**0.5 Independence guard test.** A test that parses (AST) every module in
`validators/benchmarking/` and fails if it imports from `analytics_engine` or
calls a denied list of primary methods.
*Done when:* the test passes on the current code after 0.4 and fails on a
planted violation.

**0.6 Reproduce the $585 discrepancy as a regression test.** Rebuild the
README example bond, compute the price under the original mismatched
convention and assert a $585.07 difference, then the aligned convention and
assert $0.00 (to the cent).
*Done when:* the test passes. **If the original bond parameters can't be
recovered, remove the $585 figure from the README.** (Needs input: the bond
terms used.)

**0.7 Synthetic-data helper and labeling.** A
`market_data/synthetic.py` with seeded generators (returns, curves) that tag
output (`DataFrame.attrs["synthetic"] = True` plus a source string); scripts use it
and print a "SYNTHETIC DATA" banner.
*Done when:* every script that fabricates data goes through the helper, and
a test checks the label is present.

**0.8 README truth pass.** Remove planned-work sections (they live here), label
synthetic results, and make every metric in "Current Validation Metrics"
cite the test or script that produces it. Apply the corrected claim wording in section 2.
*Done when:* every README claim maps to a ✅ row above.

### Phase 1 — Finish VaR / ES / backtesting (claim 2)

**1.0 Resolve finding P1 (primary time axis).** ✅ Done on branch
`task-1.0-coupon-date-nodes` with option (a); see the findings register.
Original task: choose one consistent spec
and fix the PRIMARY. Either (a) bootstrap nodes at the actual coupon dates in
ACT/365 time, or (b) discount on a period-count (ACT/ACT ISMA) time axis.
*Done when:* primary and the independent challenger agree to $0.01 on the
synthetic flat curve and the real 2026-08-31 curve with **unchanged**
tolerances; the P1 tests are flipped to assert agreement; the README states
the convention.

**1.1 Rolling backtest in the library.** ✅ Done on branch
`task-1.1-rolling-var`. `risk/var/rolling.py` forecasts with any of the 3
engines; judging stays in `validators/backtesting` (`VaRBacktester` takes
its series directly). `scripts/backtest_historical_var.py` now uses it, with
identical output.
*Done when:* tests prove there is no look-ahead (a huge shock planted at day *t*
does not change the forecast for *t*), window length is respected, and all 3
engines run through it. A planted look-ahead bug (window shifted one day)
makes 6 tests fail.
**Decisions (owner, 2026-12-22):**
1. Forecaster in `risk/var/rolling.py`; judging stays in `validators/`.
2. ES included; 1.2 is done.
3. Position values held fixed.
4. Fixed window of 250 rows.
5. Windows count usable rows (every instrument has a finite return);
   fewer than 251 fails with the counts.
6. Monte Carlo: 100K simulations. The per-date seed is derived from
   (base seed, calendar date) with `np.random.SeedSequence`, not base
   seed + row index, so a date keeps its seed when earlier history is
   added or removed. Unit tests use 2,000 simulations, except one run at
   the 100K default.
7. Both 99% and 97.5% are run.

**1.2 Rolling ES series.** ✅ Done with 1.1: the same runner records ES
alongside VaR.
*Done when:* tested for all 3 engines; ES ≥ VaR asserted on each date.

**1.3 Christoffersen conditional coverage.** ✅ Add LR_cc = LR_uc + LR_ind (df=2)
to the backtest result.
*Done when:* LR_cc is tested against hand-computed values.
Done in `validators/backtesting/conditional_coverage.py`, reported by
`VaRBacktester`. LR_uc is Kupiec on all T days and LR_ind is Christoffersen on
the T − 1 transitions; the convention was fixed before any result was seen.
p = exp(−LR_cc/2) (2 df) is asserted exactly. `overall_passed` is unchanged
(Kupiec and independence); LR_cc has its own verdict. When LR_cc fails
while both component tests pass, the result sets
`conditional_coverage_warning` and adds a message to `warnings` (owner
decision, tested on a synthetic borderline case: LR_uc 3.03 and LR_ind 3.10
pass, LR_cc 6.13 fails).

**1.4 MC vs parametric convergence test.** With the same inputs, assert MC
VaR is within *k* × the analytic Monte Carlo standard error of the quantile
(the tolerance is derived, not guessed).
*Done when:* the test passes with the derivation documented in the test.
✅ `tests/unit/test_monte_carlo_convergence.py`. SE_VaR = σ√(q(1−q)/N)/φ(z)
and SE_ES from the Manistre–Hancock tail-mean variance; K = 4 SE
(2·(1−Φ(4)) = 6.3e-5 per comparison). Twelve fixed-seed cases at
N = 100,000 (two portfolios, both levels, three seeds) pass for VaR and ES. A
calibration test checks the SE formulas over 400 seeds: standardized errors
have mean ≈ 0 and sd ≈ 1, within 4× their own sampling error. Resolution:
4 SE at 99% corresponds to a 2.0% relative error in volatility.

**1.5 Backtest all 3 methods** via a script and a report table (synthetic, labeled).
*Done when:* the script runs end to end and an integration test covers a small window.
✅ `scripts/backtest_var_methods.py` prints all six cases with Kupiec,
Christoffersen and LR_cc. `tests/unit/test_backtest_var_methods_script.py`
runs it end to end (100K Monte Carlo, ~30 s) and pins every exception count
and statistic. The small-window coverage is in `test_rolling_var.py`.

**1.6 Real returns: VaR method comparison on real history.** Run the 3
methods (1.5) on a fixed-weight portfolio of Ken French daily industry
portfolios (task 7.1; Tiingo's free plan is ruled out). Use rolling 250-day
windows over the full history and report Kupiec, Christoffersen and LR_cc
per method, for the full period and for the 2008 and March 2020
sub-periods. Unit tests use mocked or synthetic files; no Ken French data
is committed (no redistribution).
*Depends on:* 1.1–1.5, 7.0, 7.1.
*Done when:*
- The script reproduces its table from the cached file, whose SHA-256 is
  recorded in the manifest.
- An integration test covers the pipeline on a labelled synthetic file of
  the same format.
- The README shows the table **only after** publishing is approved in
  DATA.md, citing the library and the date range.

🟡 Built: `scripts/backtest_ken_french_var.py` (10 industries, value-weighted,
$1m hypothetical position in each, full history 1926–2026). Periods, window,
levels, simulations and seed were fixed before any result was seen. Forecasts
are cached in `data/cache/ken_french/` keyed by the file's SHA-256, and
`validators/backtesting/periods.py` judges each period.
`tests/unit/test_backtest_ken_french_script.py` runs the script on a
synthetic file of the same format. **Results were shown to the owner and not
published**; the README gets them only after approval in DATA.md.

**1.7 (Go further) ES backtest.** Acerbi–Szekely Z2 test, plus Basel
traffic-light zones for VaR.
*Done when:* both are tested against known-answer cases.

### Phase 2 — Multi-asset pricing (claim 1)

**2.1 Instrument base + equity.** Common `Instrument` interface (`price(market)`);
cash equity with delta.
*Done when:* tested, and `Position` can hold any instrument.

**2.2 European option, Black-Scholes primary.** Price, delta, gamma, vega,
theta, rho.
*Done when:* known textbook values match (e.g. Hull: S=42, K=40, r=10%,
σ=20%, T=0.5 → call 4.76, put 0.81) and put–call parity holds to 1e-10.

**2.3 Implied volatility solver.**
*Done when:* round-trip price → vol → price is tested across a grid, plus
failure cases (price below intrinsic value).

**2.4 Finite-difference Greek validator** (`validators/sensitivity/`).
*Done when:* analytic Greeks match central differences within a tolerance
derived from the step size; also used for bond DV01.

**2.5 Vanilla interest-rate swap.** Fixed vs floating, single-curve: NPV, par
rate, PV01. Curve = Treasury zero curve as a **labeled proxy**, or a labeled
synthetic SOFR curve.
*Done when:* par swap NPV = 0 to 1e-8 and PV01 matches the FD validator.

**2.6 Futures.** Equity-index futures fair value (cost of carry, dividend
yield) and a simple rate future.
*Done when:* tested against hand-computed values.

**2.7 Full-revaluation portfolio.** A portfolio of mixed instruments is priced
from a market state.
*Done when:* tested with one instrument of each type.

### Phase 3 — Challenger and regression suite (claim 4)

**3.1 Comparison framework.** Generic record (instrument, market state,
scenario, metric, primary, challenger, tolerance + justification, pass) and a
grid runner that **counts** comparisons; results go to CSV/DB.
*Done when:* tested with a toy primary/challenger pair.

**3.2 Option challengers (methods 3–6 in D4).** QuantLib analytic,
QuantLib FD PDE, own CRR tree, own Monte Carlo, none importing the primary
BS code.
*Done when:* each passes on a grid with tolerances derived per method
(tree/PDE grid error, MC standard error), and the guard test (0.5) covers
them.

**3.3 Swap and futures challengers** (QuantLib `VanillaSwap`; independent
carry formula).
*Done when:* they pass on grids.

**3.4 Stress scenarios (≥10).** `risk/stress/`: parallel ±100/±200bp,
steepener, flattener, key-rate 2Y/10Y, equity −20%, vol +50%, combined
risk-off, plus 2 historical (2008, March 2020) when real data exists.
The historical scenarios are built in task 7.7. Volatility shock sizes for
*published* scenarios come from the realized volatility of Ken French returns
or are stated assumptions, not from VIX (flag R1).
*Done when:* each scenario is a tested object applied to a full-revaluation
portfolio.

**3.5 Large regression run.** The grid × scenarios × metrics × challengers
reports ≥ 10K comparisons, all passing.
*Done when:* the count is printed by the runner (not hard-coded) and the run is in CI.

**3.6 Golden-file regression.** Snapshot primary outputs; CI fails on unexplained drift.
*Done when:* a deliberate change to a pricer fails CI.

### Phase 4 — Barra-style factor model (claim 3) — 7 factors per D3

**4.1 Synthetic cross-sectional universe** (labeled) with known true factor
returns and exposures.
*Done when:* the generator is tested and the seed is fixed.

**4.2 Exposures.** Standardized (cap-weighted z-score) size, value and
momentum; technology and financials dummies; US / non-US country dummies
(D3).
*Done when:* tested (mean 0 / std 1 under the stated weighting).

**4.3 Cross-sectional WLS regression** per date → factor and specific returns,
with the industry-sum constraint.
*Done when:* it recovers known factor returns on synthetic data within a
stated statistical tolerance.

**4.4 Factor covariance (EWMA) + specific variance.**
*Done when:* tested on known inputs.

**4.5 Risk decomposition.** σ² = xᵀBFBᵀx + xᵀDx; systematic vs specific; per-factor
contributions (Euler).
*Done when:* contributions sum to total variance to 1e-10.

**4.6 (Optional) Real US data.** EDGAR fundamentals (7.8), SIC
industries, and prices from the source still open in D2. US issuers only:
the non-US country factor stays synthetic unless a free non-US source is
found (flag R3).
*Depends on:* 4.1–4.5, 7.8, D2.
*Done when:* exposures are built point-in-time (by filing date, tested for
no look-ahead), and the decomposition runs on one real date with the source
cited.

### Phase 5 — XML batch, optimization, CI pipeline (claim 4)

**5.1 XML request schema** (XSD) + `lxml` parser with validation errors.
*Done when:* valid and invalid requests are tested.

**5.2 Batch runner.** Executes Price, DV01, VaR, ES, Stress and
FactorAttribution from a request; writes XML/CSV results.
*Done when:* an end-to-end test runs from an XML file to a results file.

**5.3 Portfolio optimization.** Min-variance, max-Sharpe, target return,
position/factor/tracking-error constraints (scipy).
*Done when:* unconstrained min-variance matches Σ⁻¹1 / (1ᵀΣ⁻¹1) and
constraints are respected in tests.

**5.4 XML-driven factor attribution (7 factors) and optimization.**
*Done when:* the batch runner covers both end to end.

**5.5 CI runs the batch + regression suite** and uploads artifacts.
*Done when:* artifacts appear on a CI run.

### Phase 6 — Go further

- 6.1 Filtered historical simulation / EWMA volatility VaR.
- 6.2 Student-t / fat-tailed Monte Carlo; full-revaluation MC.
- 6.3 Key-rate durations; clean price / accrued interest.
- 6.4 ~~Auto-generated validation report~~: superseded by 9.3.
- 6.5 ~~API endpoints for pricing, VaR and batch requests~~: superseded by
  8.2 (curves, bond check, VaR backtest) and 11.1 (what-if). Batch requests
  over the API come after 5.2.
- 6.6 Property-based tests (`hypothesis`) for pricers and VaR invariants.

### Phase 7 — Real data from free sources

Terms for every source are in [DATA.md](DATA.md), checked 2026-12-22.
Re-check them when a task starts. No downloaded data is committed. Unit
tests use mocked responses or labelled synthetic files in the source's
format.

**7.0 Data plumbing.** A download helper that:
- writes only under `data/raw/<source>/`;
- writes a manifest next to each file: URL, UTC time, SHA-256, terms version;
- refuses paths outside the gitignored folders.
Also:
- add the required notices to the README (the FRED notice, missing today);
- read the remaining Treasury policy pages and record the result in DATA.md.
*Depends on:* nothing.
*Done when:*
- Mocked-HTTP tests check the manifest fields and the path guard.
- A test runs `git check-ignore` on `data/raw/x` and `data/cache/x`.
- The FRED notice is in the README.

✅ `market_data/downloads.py` (`RawDataStore`), tested in
`tests/unit/test_downloads.py`. The FRED notice is in the README. The
Treasury policy pages were read and recorded in DATA.md.

**7.1 Ken French loader.** Parse the daily industry-portfolio and factor
ZIP/CSV files:
- multiple header blocks;
- percent → decimal at the boundary;
- the −99.99 / −999 missing-value codes;
- dates in `YYYYMMDD` form.
*Depends on:* 7.0.
*Done when:*
- Tests on a synthetic file built inside the test, in the real layout,
  cover parsing, the percent conversion (known answer), missing codes and
  a malformed file.
- A script fetches the real files into `data/raw/ken_french/`.

🟡 Industry-portfolio files are done (`market_data/providers/ken_french.py`,
`tests/unit/test_ken_french_provider.py`, fetched by the 1.6 script). The
factor files (different layout) are still to do; they are first needed in
Phase 4.

**7.2 Reserved.** Real-history VaR comparison is task 1.6.

**7.3 New York Fed SOFR loader.** Load the overnight SOFR history, plus the
published 30/90/180-day averages and the SOFR Index. Read the Markets API
terms first (DATA.md says they are unchecked).
*Depends on:* 7.0.
*Done when:*
- Mocked tests pass, including the percent → decimal conversion.
- **Known answer:** our own compounding of daily SOFR (ACT/360, business
  days, weekend rates carried) reproduces the NY Fed's published 30-day
  average to its published 5 decimal places on at least 20 test dates.
- Output carries the NY Fed notice.

**7.4 ECB FX loader, FX risk and FX forwards.** Load the euro reference
rates and derive USD cross rates, labelled "modified" as the ECB terms
require. Add FX positions to the portfolio and FX to the VaR risk factors.
Price FX forwards by covered interest parity, F = S · DF_foreign / DF_domestic.
The EUR discount curve is a labelled assumption unless an ECB rate source
(€STR or the ECB Data Portal) is terms-checked first.
*Depends on:* 7.0, 2.1.
*Done when:*
- Loader tests pass, including the cross-rate known answer.
- A forward has a known answer and an independent challenger (QuantLib
  `FxForward` or a hand formula outside the primary).
- FX VaR is tested on a two-asset case with a closed-form parametric answer.

**7.5 DTCC terms check (blocked, needs a browser).** Read the PPD terms
and record in DATA.md:
- whether historical files can be downloaded and automated;
- how far back they go;
- whether derived statistics may be published.
*Depends on:* nothing (owner or browser access).
*Done when:* DATA.md has a verdict. If use is not allowed, 7.6 becomes
local-only or is dropped, and that is written here.

**7.6 Swap-rate reality check.** Compare our model's par SOFR swap rates
(2.5) with the median traded SOFR OIS par rate per tenor on the same date.
Report trade count and IQR for each tenor.
*Depends on:* 2.5, 7.3, 7.5.
*Done when:*
- A per-tenor table shows model vs traded rates, with every difference
  explained. A Treasury-proxy curve differs from swaps by the swap spread,
  so it is reported as a measured basis, not a pass (flag R2).
- If a curve is fitted to traded swaps, it is tested out of sample (fit
  on some tenors or days, compare on others), never on the trades it was
  fitted to.
- A test on a synthetic trades file of the same format passes.

**7.7 Crisis replay: 2008 and March 2020.** Historical scenarios built
from actual daily moves over stated windows:
- 2008-09-01 to 2008-12-31;
- 2020-02-19 to 2020-04-30.
The moves are Treasury curve changes, Ken French equity returns and ECB FX
rates, applied to the full-revaluation portfolio (2.7). Also report how each
VaR method's exceptions cluster in each window. There is no SOFR or DTCC
data in 2008 (flag R4). VIX is used only locally (R1).
*Depends on:* 3.4, 2.7, 7.1, 7.4, 1.6.
*Done when:*
- **Known answer:** replaying a linear portfolio of Ken French portfolios
  gives exactly the weighted sum of the actual returns.
- The windows and sources are in the output.
- Results are published only after the approval in DATA.md.

**7.8 SEC EDGAR fundamentals loader.** Read the bulk `companyfacts.zip` and
the JSON API. Requirements:
- a rate limiter of at most 10 requests/second;
- a User-Agent read from `.env`, with an error if it is missing;
- a point-in-time view keyed by *filing* date.
*Depends on:* 7.0.
*Done when:*
- Mocked tests cover the limiter and the missing User-Agent error.
- **Known answer:** a later restatement does not leak into an earlier date.

**7.9 VIX loader (local only).** Load the Cboe CSV into `data/raw/cboe/`.
Outputs carry `publishable=False`, and the report and README builders
refuse them (R1).
*Depends on:* 7.0, and 9.3 for the refusal check.
*Done when:* loader tests pass on a mocked CSV, and a test shows a VIX-derived
result is refused by the publisher.

### Phase 8 — Front end (FastAPI + React)

The front end does **no financial calculation**: it shows what the API
returns. The first views are curves, the bond check and the VaR backtest.

**8.0 Decisions.**
- React tooling: Vite + TypeScript is suggested.
- Chart library.
- Results served precomputed from the database, or computed on request.
*Done when:* the choices are recorded here.

**8.1 Run store.** Persist every validation run:
- inputs and their hash;
- data manifests (7.0);
- git SHA and model version;
- outputs, each with a stable result ID.
Phases 9, 10 and 11 build on this.
*Depends on:* existing `database/`.
*Done when:* tests write and read a run, and re-running the same inputs on
the same code gives identical outputs.

**8.2 API endpoints:** `/curves/{date}`, `/bond-check`, `/var-backtest`,
with Pydantic response models. Each response carries the synthetic label
and source attribution.
*Depends on:* 8.1.
*Done when:* `TestClient` tests cover normal, not-found and invalid-input
cases with no network access, and the OpenAPI schema is generated.

**8.3 React app scaffold** in `frontend/`. Add a CI job for lint,
type-check and unit tests (Vitest).
*Depends on:* 8.0.
*Done when:* the CI job is green.

**8.4 Curve view:** par, primary zero and challenger zero curves; a node
table with per-node pass/fail.
*Depends on:* 8.2, 8.3.
*Done when:* component tests with a mocked API show the displayed values
equal the API values.

**8.5 Bond check view:** primary vs challenger price, per-cash-flow
discount factors, and the gap.
*Depends on:* 8.2, 8.3.
*Done when:* component tests pass.

**8.6 VaR backtest view:**
- VaR series against P&L, with exceptions marked;
- Kupiec, Christoffersen and LR_cc results;
- synthetic and source badges.
*Depends on:* 8.2, 8.3, 1.3.
*Done when:* component tests pass.

**8.7 End-to-end test** (Playwright) of the three views against a seeded
backend.
*Depends on:* 8.4–8.6.
*Done when:* it runs in CI.

### Phase 9 — Validation reports and model inventory

**9.1 Model inventory.** Each model record holds:
- ID, name, primary or challenger, owner, version;
- status: in development / validated / conditionally approved / rejected /
  retired;
- last validation date;
- open issues.
Every primary and challenger in the code is registered.
*Depends on:* 8.1.
*Done when:* tests cover registration, the last validation date updating
automatically from a run, and the open-issue count.

**9.2 Findings tracker.** Findings with severity, status, linked model and
linked tests. Import P1–P3 from the findings register as closed.
*Depends on:* 9.1.
*Done when:* tests cover the status lifecycle, and the inventory shows
open-issue counts.

**9.3 Validation report generator (deterministic, no AI).** Sections:
method, assumptions, tests (pass/fail from the run store), findings,
limitations, and data sources with their DATA.md attribution. Output is
Markdown and HTML.
*Depends on:* 8.1, 9.2.
*Done when:*
- A report for the bond challenger is generated and snapshot-tested.
- A test parses every number in the report and finds it in the run store.
- Synthetic labels carry through, and unapproved sources are refused.

**9.4 Inventory and report views** in the front end.
*Depends on:* 8.3, 9.1–9.3.
*Done when:* component tests pass.

### Phase 10 — AI (optional layer)

Rules (CLAUDE.md):
- The code computes every number; the AI never does.
- The core platform and its tests work without AI or API keys.
- No third-party data goes to an AI service without approval logged in
  DATA.md.

**10.0 Decisions.**
- Hosted or local model, or both behind one interface. See section 5.
- A monthly budget.
- Whether our own computed results (containing no raw third-party data)
  may be sent to a hosted service.
- Pass thresholds for 10.2–10.5, **set before the first evaluation run
  and never tuned afterwards.**
*Done when:* the decisions are recorded here, and costs are measured on the
10.6 sample instead of estimated.

**10.1 AI boundary package (`ai/`).**
- A provider interface with hosted, local and fake implementations.
- A placeholder format: AI text refers to `{{r:<result_id>}}` and code
  fills in the values.
- A numeric checker.
- With no provider configured, AI features are off.
*Depends on:* 8.1.
*Done when:*
- A CI job with no keys and no AI packages runs the full core suite green.
- Checker tests reject a planted wrong number, a unit mismatch (bp vs %),
  a rounding change and a number with no matching result.

**10.6 AI test harness** (built right after 10.1).
- Versioned evaluation sets of our own text (no third-party data).
- A fake provider for deterministic CI tests.
- A live evaluation script, run by hand, that records score, tokens and
  cost per case.
*Depends on:* 10.1.
*Done when:* fake-provider tests run in CI on both operating systems, and
the live script prints score and cost.

**10.2 Report drafting.** The AI writes the narrative around a 9.3 report,
using placeholders only. The checker blocks any literal number that does
not match a stored result.
*Depends on:* 9.3, 10.1, 10.6.
*Done when:* on the evaluation set, 100% of shown numbers trace to results
(a hard gate), and a quality score against a written rubric is recorded.

**10.3 Discrepancy investigator.** An agent with read-only tools that are
our own code:
- reprice with a stated convention;
- per-cash-flow diff;
- curve-node diff;
- day-count and date checks.
It chooses which to run and explains the result. Every claim in its
explanation must cite a tool result.
*Depends on:* 10.1, 10.6, 3.1.
*Done when:* against the 10.0 threshold, it identifies the root-cause
category on:
- planted errors: wrong day count, shifted date, perturbed curve node,
  wrong compounding, dropped bill quote;
- **both known cases:** the $585.07 gap (30/360 vs ACT/ACT ISMA) and the
  $106.46 gap (P1, nominal vs actual time axis).

**10.4 Q&A over stored results.** Answers come from structured queries on
the run store (tools, not free text), cite result IDs, and **refuse when no
result exists**.
*Depends on:* 8.1, 10.1, 10.6.
*Done when:* an evaluation set of questions with known answers, including
unanswerable ones, meets the 10.0 threshold, with 100% refusal on the
unanswerable ones.

**10.5 Plain English → XML requests.** The AI produces an XML request.
Every request is validated against the XSD (5.1) before anything runs;
invalid requests come back with the validator error. Expensive runs need
confirmation.
*Depends on:* 5.1, 5.2, 10.1, 10.6.
*Done when:* 100% of executed requests pass the XSD, and semantic accuracy
on the evaluation set meets the 10.0 threshold.

### Phase 11 — The rest of the product

**11.1 What-if tool** for rate shocks (parallel, twist, key-rate) and
volatility shocks, through the stress engine (3.4), in the API and UI.
*Depends on:* 3.4, 2.7, 8.2.
*Done when:*
- A what-if result equals the stress-engine result for the same shock.
- A +1bp parallel shock matches −DV01 within a derived convexity bound.

**11.2 Daily monitoring.** One idempotent command runs a given date:
fetch new data, run the curve and cross-source checks, update VaR
exceptions, and write the run store.
- A failing source is reported and doesn't stop the others.
- Scheduling is local (flag R7).
*Depends on:* 7.0, 8.1.
*Done when:* tests with mocked sources cover the success, partial-failure
and re-run cases.

**11.3 Data-quality view:** per source and date, show arrival, staleness,
missing tenors, jumps and cross-source differences.
*Depends on:* 11.2, 8.3.
*Done when:* planted stale, missing and spike data are each flagged in tests.

**11.4 Model limits and alerts.** Limits are configured, each with a
written justification:
- challenger gap above $0.01;
- Basel red zone;
- data more than one business day stale;
- VaR utilization.
A breach creates an alert record. Email or webhook delivery is off by
default.
*Depends on:* 9.1, 11.2.
*Done when:* every limit type is tested with a breach and a non-breach.

**11.5 Model change tracking.** Each run records git SHA, model version and
config hash. A changed primary flips its inventory status to "revalidation
required" and links the golden-file diff (3.6).
*Depends on:* 9.1, 3.6.
*Done when:* a test bumps a model version and sees the status flip.

**11.6 P&L explain.** Split day-over-day P&L into time/carry, curve
(parallel and key-rate), volatility, FX and an unexplained residual, two
ways: risk-based (Greeks) and revaluation-based (step-wise). The portfolio
is labelled synthetic (R10).
*Depends on:* 2.7, 6.3, 8.1.
*Done when:*
- **Known answer:** for a bond, revaluation components plus residual equal
  the actual P&L exactly.
- The risk-based residual is tested to shrink with the move size and grow
  with convexity.

**11.7 Counterparty exposure on swaps.** EE, EPE and PFE (97.5%) for
uncollateralized swaps, from simulated rates (1-factor Hull-White). The
parameters are **labelled assumptions**, because calibration data
(swaption volatilities) is not free (R6).
*Depends on:* 2.5, 3.2.
*Done when:*
- **Known answer:** for a single-period forward, simulated EE matches the
  Bachelier formula within a derived Monte Carlo standard error.
- PFE ≥ EE at every date.

**11.8 Docker setup.** Docker Compose for the API and the built front end,
with a SQLite volume. `data/` is mounted from the host, never copied into
the image.
*Depends on:* 8.2, 8.3.
*Done when:*
- `docker compose up` serves both.
- CI builds the image.
- A test checks the image contains nothing under `data/raw` or `data/cache`.

---

## 4. Planning flags (round 2, 2026-12-22)

Items that are unrealistic as worded, need paid data, or need a decision.

- **R1. Cboe VIX can't be published.** Cboe's terms allow personal,
  non-commercial use only; publishing derived numbers or charts needs
  Cboe's written consent and a licence. The same applies through FRED
  (`VIXCLS` is marked copyrighted). VIX is also not option *prices*: it
  is one 30-day implied volatility on the S&P 500, with no smile and no
  strikes. So "option tests" with VIX means pricing at a VIX-level
  volatility (an input scenario), not checking a pricer against the
  market. Plan:
  - VIX work stays local (7.9);
  - published volatility shocks come from realized volatility or stated
    assumptions;
  - option pricers are checked against challengers (3.2), not market data.
- **R2. No free SOFR swap curve.** The NY Fed publishes only overnight
  SOFR and averages; OIS and futures quotes are paid data. A Treasury proxy
  curve differs from swap rates by the swap spread, which can be tens of
  basis points and of either sign. So the "swap rate reality check"
  measures and explains a basis; it cannot pass at a tight tolerance.
  Fitting a curve to DTCC trades and comparing it with the same trades
  would be circular, so 7.6 requires an out-of-sample test. DTCC's terms
  are also unverified (7.5).
- **R3. A Barra-style model on real data is only partly possible for free.**
  - Ken French gives factor *return series*, not the per-stock exposures
    a cross-sectional model estimates.
  - EDGAR gives fundamentals but no prices (D2 is still open).
  - EDGAR covers mostly US filers.
  So the real-data model (4.6) is US-only and optional, and the non-US
  country factor stays synthetic. Ken French factors can still serve as a
  time-series sanity check on the synthetic model's style factors.
- **R4. The 2008 replay is rates, equities and FX only.** SOFR starts in
  2018. DTCC public swap data starts after the post-2012 reporting rules
  (to be confirmed in 7.5). LIBOR history is licensed (ICE).
- **R5. Scope.** Front end, reports and inventory, AI and the eight
  Phase 11 items are each multi-week efforts part-time. React and
  Playwright add a Node toolchain and a second CI surface. The core
  (Phases 1–5 and 7) should be finished first, as ordered.
- **R6. Counterparty exposure parameters are assumptions.** Calibrating
  Hull-White needs swaption or cap volatilities, which are paid data.
  Exposures will be labelled as computed under assumed parameters, without
  collateral or netting beyond a single netting set.
- **R7. Daily monitoring on GitHub Actions doesn't fit the data rules.**
  Runners are ephemeral, and uploading fetched data as artifacts would
  redistribute it. An always-on host costs money. Plan: a local scheduled
  run, with only approved, derived results ever published.
- **R8. "AI checks every number" holds only by design.** Numbers a model
  writes as free text can't be trusted, so the AI writes placeholders
  and code inserts and checks the values (10.1). "Tests that validate the
  AI" measure behaviour on evaluation sets; they don't prove correctness.
  Thresholds are fixed before runs (10.0).
- **R9. The Ken French permission "may be rescinded".** Results published
  from it may have to come down. No test or core feature may depend on
  having the files.
- **R10. P&L explain and exposure use a synthetic portfolio.** With no
  real positions, the portfolio is labelled synthetic even when the market
  data is real.

## 5. AI options: hosted vs local (for decision 10.0)

**Hosted (Anthropic API).** List prices per million tokens, from the
Claude API reference cached 2026-11-03. Re-check the live pricing page
before deciding.

| Model | Input $/MTok | Output $/MTok | Notes |
|---|---:|---:|---|
| Claude Opus 5.5 (`claude-opus-5-5`) | 4.00 | 20.00 | Cache reads $0.20/MTok |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | 2.00 | 10.00 | Cache reads $0.10/MTok |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | 0.10 | 0.50 | Prompts up to 100K tokens; $0.50 / $2.50 above that |

The Message Batches API costs 50% of list price, for non-urgent jobs such
as overnight report drafting. Prompt caching cuts the cost of repeated
context (system prompt, XSD, tool definitions).

**Estimated cost per task.** The token counts below are assumptions, to be
replaced by measurements in 10.0/10.6.

| Task | Assumed tokens | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---:|---:|---:|
| Report draft (10.2) | 30K in, 4K out | ~$0.20 | ~$0.10 | ~$0.005 |
| Investigator run (10.3) | 15 turns: 300K in (90% cache reads), 15K out | ~$0.50 | ~$0.25 | ~$0.02 |
| Q&A answer (10.4) | 8K in, 0.5K out | ~$0.04 | ~$0.02 | ~$0.001 |
| NL → XML (10.5) | 6K in, 1K out | ~$0.04 | ~$0.02 | ~$0.001 |

Example month: 20 reports, 50 investigations, 500 questions, 200 XML
requests. That comes to roughly $58 on Opus 5.5, $29 on Sonnet 5.5 or $2 on
Haiku 5.5, at list price before batch discounts.

**Local (open-weight models via llama.cpp or Ollama).**
- No per-token fee; the cost is hardware, power and setup time.
- Data never leaves the machine, which helps with the data rules: no
  approval is needed to send data to a service.
- Rough hardware: quantized ~7–9B models run on 16 GB RAM (slowly on CPU)
  or an 8 GB GPU; ~30B models need about a 24 GB GPU; 70B-class models
  need 48 GB+ of GPU memory.
- This machine's GPU has not been checked.
- Smaller local models are generally weaker at multi-step tool use (10.3)
  and long, faithful drafting (10.2).
- Placeholders and XSD validation catch wrong numbers and malformed XML
  whichever model is used, but not weak reasoning.

**Suggestion for 10.0 (the owner decides):**
- Build the provider interface first (10.1).
- Run the 10.6 evaluation sets on one hosted and one local option.
- Choose per task on measured score and cost.
- A likely split: hosted for the investigator and report drafting; local
  is plausible for Q&A and NL → XML, where tools and the XSD constrain the
  output.

## 6. Out of scope

- **Consumer credit risk** (scorecards, PD/LGD on consumer loans, bureau
  data). Not planned, and no consumer credit data is to be collected.
