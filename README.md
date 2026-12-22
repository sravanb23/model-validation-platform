# Financial Model Validation & Risk Analytics Platform

A Python/QuantLib platform for independent financial model validation:
market-data controls, curve construction, fixed-income pricing and risk,
portfolio VaR and Expected Shortfall, statistical VaR backtesting, and
challenger models that are kept independent of the models they challenge.

This README describes only what is built and tested. Planned work, open
findings and the status of each target capability are in
[ROADMAP.md](ROADMAP.md).

---

## Current validation metrics

Every figure below is backed by a passing test or a script.

| Capability | Result | Evidence |
|---|---:|---|
| U.S. Treasury par curve coverage | **13 tenors, 1M–30Y** | `market_data/providers/treasury.py`, `tests/unit/test_treasury_provider.py` |
| Treasury vs FRED reconciliation | **11 tenors, 2 sources** ¹ | `market_data/validation/treasury_fred.py`, `tests/unit/test_treasury_fred_curve_validation.py` |
| Bootstrapped zero curve | **60 semiannual nodes, 6M–30Y** (plus the 1M–4M bill points) | `tests/unit/test_curve_bootstrap.py` |
| QuantLib curve challenger | **64 / 64 nodes pass** (4 bill + 60 semiannual; real 2026-08-31 curve and a synthetic flat curve) | `tests/unit/test_quantlib_curve_validation.py` |
| Independent bond challenger (QuantLib) | **all 4 tested bonds agree within $0.01** (largest residual $1e-9), both on and between curve nodes; before fixes P1–P3 the gaps were up to $106.46 |  `tests/unit/test_quantlib_bond_challenger.py` |
| Historical bond discrepancy | **$585.07 reproduced and root-caused** (30/360 vs ACT/ACT coupons) | `tests/unit/test_bond_discrepancy_regression.py` |
| Challenger independence | **enforced by a static (AST) guard test** | `tests/unit/test_challenger_independence.py` |
| VaR methodologies | **3** (historical, parametric, Monte Carlo), each with ES | `tests/unit/test_*_var.py` |
| Monte Carlo scenarios | **100,000 per run** (engine default) | `tests/unit/test_monte_carlo_var.py` |
| Statistical VaR tests | **Kupiec POF, Christoffersen independence and conditional coverage**, pinned to known answers | `tests/unit/test_kupiec.py`, `test_christoffersen.py`, `test_conditional_coverage.py`, `test_var_backtest.py` |
| Rolling 250-day VaR + ES forecasts | **3 methods × 99% and 97.5%**, no look-ahead (planted-shock test), ES ≥ VaR on every date | `risk/var/rolling.py`, `tests/unit/test_rolling_var.py` |

¹ FRED's `DGS*` series republish the Treasury's own par yields, so this is a
data-pipeline consistency check, not a comparison of independent sources.

**All VaR, ES and backtest results so far use synthetic i.i.d. normal
returns.** Scripts that use synthetic data print a `SYNTHETIC DATA` banner.

### Rolling backtest on synthetic data

**SYNTHETIC DATA:** 1,000 days of i.i.d. normal returns (seed 42) on a
made-up 2-asset portfolio ($1.0m and $0.75m), so these numbers show the
pipeline works and say nothing about real markets.

Each forecast uses the 250 rows before its date, with position values held
fixed, giving 750 forecasts per row. Monte Carlo uses 100,000 simulations
with a seed per date. The tests are at 5% significance.

| Method | Level | Expected | Exceptions | Kupiec LR (p) | Christoffersen LR (p) | Conditional coverage LR (p) |
|---|---|---:|---:|---|---|---|
| Historical | 99% | 7.50 | 10 | 0.762 (0.38) pass | 0.271 (0.60) pass | 1.033 (0.60) pass |
| Historical | 97.5% | 18.75 | 20 | 0.084 (0.77) pass | 0.345 (0.56) pass | 0.429 (0.81) pass |
| Parametric | 99% | 7.50 | 13 | 3.342 (0.068) pass | 0.459 (0.50) pass | 3.801 (0.15) pass |
| Parametric | 97.5% | 18.75 | 23 | 0.923 (0.34) pass | 0.116 (0.73) pass | 1.039 (0.60) pass |
| Monte Carlo | 99% | 7.50 | 13 | 3.342 (0.068) pass | 0.459 (0.50) pass | 3.801 (0.15) pass |
| Monte Carlo | 97.5% | 18.75 | 23 | 0.923 (0.34) pass | 0.116 (0.73) pass | 1.039 (0.60) pass |

Sources:
- Every row: `tests/unit/test_backtest_var_methods_script.py`, which runs
  `scripts/backtest_var_methods.py` and pins each value.
- Historical and parametric counts are also in `tests/unit/test_rolling_var.py`.

Conditional coverage is LR_uc + LR_ind with 2 degrees of freedom: Kupiec on
all days plus independence on the day-to-day transitions. The overall
verdict is still Kupiec and independence; when conditional coverage fails
while both of those pass, the backtest raises a warning instead (none of the
six cases above does).

On normal data, Monte Carlo with normal draws estimates the same quantile
as the parametric method, so their exception counts match. Monte Carlo is a
check on the parametric engine here, not an independent model (task 1.4
will test this formally). ES is computed on every date, but it is not
backtested yet (task 1.7).

---

## Architecture

```text
src/model_validation_platform/
├── market_data/
│   ├── providers/        Treasury (XML), FRED (REST) and Ken French (ZIP/CSV) loaders
│   ├── schemas/          canonical Pydantic schemas
│   ├── validation/       curve quality checks, Treasury vs FRED
│   └── synthetic.py      labelled synthetic data generators
├── analytics_engine/     PRIMARY models
│   ├── curves/           par-to-zero bootstrap, zero curve
│   └── fixed_income/     bond pricing and risk
├── instruments/
│   ├── fixed_income/     FixedRateBond
│   └── portfolio/        Position, Portfolio
├── risk/var/             historical, parametric, Monte Carlo VaR + ES; rolling forecasts
├── validators/           INDEPENDENT validation of primary models
│   ├── benchmarking/     QuantLib challengers and comparison logic
│   └── backtesting/      exceptions, Kupiec, Christoffersen, conditional coverage
├── database/             SQLAlchemy persistence and lineage (SQLite)
├── api/                  FastAPI app (health endpoint only)
└── config/               settings from .env
```

`risk/` and `analytics_engine/` compute; `validators/` judge. Empty
placeholder packages for planned work are not listed.

---

## 1. Market data

**U.S. Treasury.** Daily Treasury Par Yield Curve (XML feed), 13 tenors:
1M, 2M, 3M, 4M, 6M, 1Y, 2Y, 3Y, 5Y, 7Y, 10Y, 20Y, 30Y.

**FRED.** Time series through the FRED API. Eleven Treasury tenors map to
FRED `DGS*` series (2M and 4M are not mapped). Because publication
timing differs, the comparison uses the most recent *exact common date*
rather than assuming both sources publish together.

**Quality checks.** Curve completeness, required tenor coverage, duplicate
tenors, stale observations, non-finite values, extreme daily moves, and
Treasury vs FRED consistency. Observations are normalized into canonical
Pydantic schemas before analytics use them.

**Persistence.** SQLAlchemy stores ingestion runs, curves, curve points,
quality results and data lineage. Repeated runs are kept, not overwritten.

## 2. Treasury curve construction

Treasury rates are **par yields**, not zero rates. The primary bootstrapper
(semiannual compounding, 6M short-end anchor, linear par interpolation onto
a semiannual grid, recursive discount-factor solve) produces 60 zero-rate
and discount-factor nodes from 6M to 30Y, after the 1M–4M bill points.

Each node sits on its **actual coupon date** (curve date + 6k months, month
end preserved) at ACT/365 time, the same axis the bond pricer uses. A cash
flow on a coupon date is therefore discounted with exactly the factor solved
for it. Zero rates are semiannually compounded on that ACT/365 axis.

**Interpolation convention:** log discount factors are interpolated linearly
in ACT/365 time, starting from DF = 1 at the curve date (piecewise-constant
forward rates). This is the same scheme as QuantLib's
`PiecewiseLogLinearDiscount`. Requests beyond the last node are refused.

## 3. QuantLib curve challenger

An independent QuantLib bootstrap (`PiecewiseLogLinearDiscount` on
zero-coupon helpers for the 1M–4M bills and the 6M anchor, then synthetic
par-bond helpers) is compared node by node with the primary curve. It checks
node dates, discount factors, zero rates and helper repricing. All 64 nodes
(4 bill + 60 semiannual) pass on the real Treasury curve of 2026-08-31 and on
a synthetic flat curve (discount factor tolerance 1e-8). The two share one
stated assumption, built separately in each: quotes at or below 6M are
treated as zero-equivalent rates.

## 4. Fixed-rate bonds

`FixedRateBond` generates coupon schedules (including end-of-month handling,
so 31-Aug → 28-Feb → 31-Aug, not 28-Aug) and contractual cash flows. The
primary engine computes dirty price from a zero curve, yield to maturity,
Macaulay and modified duration, convexity and DV01.

## 5. Independent bond challenger and findings

The QuantLib bond challenger builds **its own curve** from the raw par
quotes and **its own schedule**. It calls no primary pricing, curve or
cash-flow code, and a guard test fails the build if it does.

**Historical finding: $585.07, reproduced.** An earlier challenger priced the
example bond (1,000,000 face, 5% semiannual, 5 years, issued 2026-08-31, real
Treasury curve of that date) at $1,023,141.81 against the primary's
$1,022,556.74 (the primary as it was before fix P1 below). Cash-flow diagnostics showed coupons off by up to $416.67. The
cause was a 30/360 (Bond Basis) coupon day count in the challenger instead of
the contractual ACT/ACT (ISMA) coupon. Aligning the convention closed the gap
to $0.00, without widening any tolerance. A regression test rebuilds that
historical setup and reproduces both numbers to the cent.

That earlier challenger reused the primary's discount factors, which is why
it could reach exactly $0.00.

**Finding P1 (fixed): $106.46 → $0.00.** With a fully independent curve, the
challenger first priced the same bond $106.46 higher. Tests traced the whole
gap to the primary's time axis: its bootstrapper put node *k* at
t = k/2 years, but its pricer read the curve at t = days/365, so a discount
factor solved for a coupon date was read at a slightly different time. Curve
nodes now sit on the actual coupon dates. The example bond now prices at
**$1,022,663.20 in both models** (primary up from $1,022,556.74), with no
tolerance changed. On a synthetic flat curve the gap went from $102.32 to
$0.00.

**Findings P2 and P3 (fixed): bonds paying between nodes.** Two seasoned
bonds valued on 2026-08-31 pay on the 15th, between curve nodes. After fix
P1 they still differed by −$10.81 (5% 2025–2030) and −$55.08 (5% 2021–2031).
Tests split each gap exactly into two causes, both now fixed:

- **P2, interpolation method:** the primary interpolated zero rates
  linearly; QuantLib interpolates log discount factors. Log-linear discount
  interpolation is now the documented convention in the primary. The
  challenger gets it from QuantLib itself, with no primary code.
- **P3, short end:** before 6M the primary used the 1M–4M bill quotes, while
  the challenger's curve started at its 6M anchor. The challenger now builds
  its own zero-coupon helpers from the same raw bill quotes.

| Bond (5%, 1,000,000 face, real 2026-08-31 curve unless noted) | Before P1 fix | After P1 | After P2 + P3 |
|---|---:|---:|---:|
| 2026-08-31 → 2031-08-31 (README bond) | +$106.46 | $0.00 | $0.00 |
| 2026-09-01 → 2031-09-01, synthetic flat 4.75% curve | +$102.32 | $0.00 | $0.00 |
| 2025-03-15 → 2030-03-15 | −$55.70 | −$10.81 | $0.00 |
| 2021-11-15 → 2031-11-15 | +$31.33 | −$55.08 | $0.00 |

The remaining differences are at most $1e-9, at the level of floating point
and QuantLib's 1e-12 bootstrap accuracy. No tolerance was changed. Cash flows
match exactly, and yield, duration, convexity and DV01 agree. The README bond
prices at $1,022,663.20 in both models.

## 6. Portfolio model

`Position` and `Portfolio` hold signed positions with market values, long/short
flags, net and gross exposure, and aggregation. Risk engines take portfolio
objects.

## 7. VaR and Expected Shortfall

One-day VaR on linear P&L, P&L_t = Σ V_i r_{i,t}:

- **Historical simulation:** empirical VaR, ES, worst loss.
- **Parametric (delta-normal):** σ_P² = Vᵀ Σ V; VaR, normal-theory ES,
  marginal and component VaR (Euler; components sum to total VaR, tested).
- **Monte Carlo:** multivariate normal fitted to historical mean and
  covariance, 100,000 seeded scenarios by default, empirical VaR and ES,
  configurable horizon (i.i.d. scaling).

Under these normal, linear assumptions Monte Carlo VaR converges to
parametric VaR; it currently serves as a convergence check, not a different
model.

## 8. VaR backtesting

- **Exceptions:** an exception is a realized loss strictly greater than the
  VaR forecast.
- **Kupiec POF:** tests exception *frequency* against 1 − confidence. For
  250 days at 99%, the 5% non-rejection region is 1–6 exceptions; zero
  exceptions is rejected as too conservative.
- **Christoffersen:** tests exception *independence* (clustering) from the
  0→0, 0→1, 1→0, 1→1 transitions.
- **Combined backtester:** runs both tests on aligned P&L and VaR series.

Test statistics are pinned to 1e-10 against independent reference
computations. `scripts/backtest_historical_var.py` runs a rolling 250-day,
out-of-sample Historical VaR backtest on synthetic returns. The forecast for
day *t* uses only days *t−250 … t−1*.

Monte Carlo VaR and ES are checked against the parametric values within 4
derived Monte Carlo standard errors at 100,000 simulations. A calibration
test over 400 seeds checks the standard-error formulas themselves
(`tests/unit/test_monte_carlo_convergence.py`).

A loader for the Ken French Data Library and a real-history backtest script
(`scripts/backtest_ken_french_var.py`) exist and are tested on synthetic
files. Results on the real data are not published here yet: the library
does not allow redistribution, and publishing derived results needs the
owner's approval (see DATA.md).

---

## Validation principles

- **Independence:** challengers never reuse primary pricing code. This is
  enforced by `tests/unit/test_challenger_independence.py`.
- **Reconcile before changing tolerances:** discrepancies are reproduced,
  localized and explained, never absorbed by a wider tolerance.
- **Known answers:** tests prefer textbook, closed-form or independently
  computed values over "it runs".
- **Labelled synthetic data:** generated data is tagged in code and output.
- **Out-of-sample backtests:** forecasts use only information available at
  the time.

---

## Technology

Python 3.12 · NumPy · pandas · SciPy · Pydantic · QuantLib · SQLAlchemy /
SQLite · FastAPI · pytest / pytest-cov · GitHub Actions CI (Ubuntu and
Windows).

---

## Running the project

```bash
git clone https://github.com/YOUR_USERNAME/model-validation-platform.git
cd model-validation-platform
python -m venv .venv
```

Use the virtual environment's interpreter for every command:

```bash
# Windows
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest

# Linux / macOS
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest
```

Unit tests need no network access or API keys. The scripts in `scripts/`
fetch live data. For FRED, copy `.env.example` to `.env` and set
`FRED_API_KEY`.

Example scripts (run from the project root with the venv interpreter):

| Script | What it does | Data |
|---|---|---|
| `scripts/init_database.py` | create the SQLite schema | — |
| `scripts/persist_treasury_quality.py` | fetch, quality-check and store the Treasury curve | real |
| `scripts/bootstrap_treasury_curve.py` | bootstrap the stored curve | real |
| `scripts/validate_treasury_bootstrap_quantlib.py` | primary vs QuantLib curve | real |
| `scripts/validate_bond_quantlib.py` | primary vs QuantLib bond | real curve, hypothetical bond |
| `scripts/compare_var_methods.py` | the 3 VaR methods side by side | **synthetic** |
| `scripts/backtest_historical_var.py` | rolling Historical VaR backtest | **synthetic** |
| `scripts/backtest_var_methods.py` | rolling backtest, 3 methods × 99% / 97.5%, with conditional coverage | **synthetic** |
| `scripts/backtest_ken_french_var.py` | the same on Ken French industry portfolios, full history and crisis windows | real (downloads; results not published) |

---

## Disclaimer

Independent educational and research project. It is not affiliated with or
endorsed by MSCI, QuantLib, the Federal Reserve or the U.S. Treasury, and
uses no proprietary code or data. Public market data and open-source
libraries are used.

This product uses the FRED® API but is not endorsed or certified by the
Federal Reserve Bank of St. Louis.
