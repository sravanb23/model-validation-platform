# ROADMAP

Status of each target claim against the code, followed by the build plan in
order. First audit: commit `c087c40` (2026-12-22, 48 tests, 90% coverage).
Updated after Phase 0 on branch `phase-0-integrity` (2026-12-22):
**114 tests pass.**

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
| QuantLib curve challenger | ✅ | `validators/benchmarking/quantlib_curve.py` (QuantLib BondHelpers, genuinely independent bootstrap) |
| QuantLib bond challenger | ✅ | Independent since 0.4: own curve from raw par quotes, own schedule; guarded by `test_challenger_independence.py`. Full-chain price gap of $106.46 is primary finding P1 (section 2) |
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
| 250-day rolling window | 🟡 | Only in `scripts/backtest_historical_var.py`, Historical VaR only, **no tests** |
| Rolling ES | ❌ | ES computed per call but never rolled or backtested |
| Kupiec POF | ✅ | `validators/backtesting/kupiec.py`; LR / p-value pinned to 1e-10 (0.3) |
| Christoffersen independence | ✅ | `validators/backtesting/christoffersen.py`; LR pinned to 1e-10 (0.3). Conditional coverage LR_cc still missing (1.3) |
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
| $585 discrepancy | ✅ / 🟡 | $585.07 reproduced and root-caused in `test_bond_discrepancy_regression.py` (0.6). "→ $0" with an independent challenger waits on P1 (1.0) |
| CI/CD | 🟡 | `.github/workflows/ci.yml` (0.1); not yet run on GitHub (branch not pushed) |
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
*"$585 → $0" may only be claimed once finding P1 below is resolved.*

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

**But** that historical $0 relied on the challenger reusing the primary's
discount factors. With the now-independent challenger the gap is $106.46.
See finding P1.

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
| 1 | QuantLib par-curve bootstrap (`PiecewiseLogLinearDiscount` on BondHelpers) | primary par→zero bootstrap | discount factors and zero rates at 60 nodes; par-bond repricing | ✅ |
| 2 | QuantLib fixed-rate bond on its own curve and schedule | primary bond pricer | coupon schedule and amounts, full-chain dirty price, yield / duration / convexity / DV01 at a common price | ✅ (price gap P1 open) |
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

**P1 (open, primary model): time-axis mismatch between the bootstrap and the
pricer.** `ParCurveBootstrapper` solves node *k* on a nominal grid
t = k/2 years, but `BondAnalyticsEngine` reads the curve at
t = days/365. A discount factor solved for a coupon date is therefore read
at a slightly different time, except where days/365 = k/2 exactly.

Localized flow by flow in `test_price_gap_is_primary_time_axis_mismatch`:
- On a flat 4.75% par curve the correct coupon-date discount factor is
  1.02375^−k. The primary uses 1.02375^(−2·days/365).
- Gap on the README bond: **$102.32** (synthetic flat curve), **$106.46**
  (real 2026-08-31 curve). About $104 of it is the principal: the 5Y maturity
  falls 1,826 days out, i.e. 5.0027y, not 5.0.

Cash flows match exactly. Yield, duration, convexity and DV01 agree at a
common price within the original tolerances, so the gap is purely the curve
time axis. Not fixed in Phase 0; it is task 1.0.

---

## 3. Build plan (in order)

Each task is small and ends with its tests passing. Rules in
[CLAUDE.md](CLAUDE.md) apply to every task.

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

**1.0 Resolve finding P1 (primary time axis).** Choose one consistent spec
and fix the PRIMARY. Either (a) bootstrap nodes at the actual coupon dates in
ACT/365 time, or (b) discount on a period-count (ACT/ACT ISMA) time axis.
*Done when:* primary and the independent challenger agree to $0.01 on the
synthetic flat curve and the real 2026-08-31 curve with **unchanged**
tolerances; the P1 tests are flipped to assert agreement; the README states
the convention.

**1.1 Rolling backtest in the library.** `validators/backtesting/rolling.py`:
generic rolling-window forecaster over any of the 3 engines (window default
250).
*Done when:* tests prove there is no look-ahead (a huge shock planted at day *t*
does not change the forecast for *t*), window length is respected, and all 3
engines run through it.

**1.2 Rolling ES series.** Same runner records ES alongside VaR.
*Done when:* tested for all 3 engines; ES ≥ VaR asserted on each date.

**1.3 Christoffersen conditional coverage.** Add LR_cc = LR_uc + LR_ind (df=2)
to the backtest result.
*Done when:* LR_cc is tested against hand-computed values.

**1.4 MC vs parametric convergence test.** With the same inputs, assert MC
VaR is within *k* × the analytic Monte Carlo standard error of the quantile
(the tolerance is derived, not guessed).
*Done when:* the test passes with the derivation documented in the test.

**1.5 Backtest all 3 methods** via a script and a report table (synthetic, labeled).
*Done when:* the script runs end to end and an integration test covers a small window.

**1.6 Real returns.** Loader for the price source chosen in D2 (Tiingo's
free plan is ruled out). Unit tests use mocked responses; no raw vendor data
is committed. A test fixture is allowed only if the source's terms permit
storing it.
*Done when:* the backtest runs on real data and the README states the source
and date range.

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

**4.6 (Optional) Real US data** — EDGAR fundamentals + SIC industries + prices.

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
- 6.4 Auto-generated validation report (findings, limitations, PASS/FAIL).
- 6.5 API endpoints for pricing, VaR and batch requests.
- 6.6 Property-based tests (`hypothesis`) for pricers and VaR invariants.
