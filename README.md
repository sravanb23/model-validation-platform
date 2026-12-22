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
| QuantLib curve challenger | **60 / 60 nodes pass** (real 2026-08-31 curve and a synthetic flat curve) | `tests/unit/test_quantlib_curve_validation.py` |
| Independent bond challenger (QuantLib) | cash flows match; yield, duration, convexity and DV01 agree at a common price; **full-chain price gap $106.46 = open finding P1** | `tests/unit/test_quantlib_bond_challenger.py` |
| Historical bond discrepancy | **$585.07 reproduced and root-caused** (30/360 vs ACT/ACT coupons) | `tests/unit/test_bond_discrepancy_regression.py` |
| Challenger independence | **enforced by a static (AST) guard test** | `tests/unit/test_challenger_independence.py` |
| VaR methodologies | **3** (historical, parametric, Monte Carlo), each with ES | `tests/unit/test_*_var.py` |
| Monte Carlo scenarios | **100,000 per run** (engine default) | `tests/unit/test_monte_carlo_var.py` |
| Statistical VaR tests | **Kupiec POF + Christoffersen independence**, pinned to known answers | `tests/unit/test_kupiec.py`, `test_christoffersen.py`, `test_var_backtest.py` |
| Rolling 250-day VaR backtest | Historical VaR only, **synthetic data**, script (no library code yet) | `scripts/backtest_historical_var.py` |

¹ FRED's `DGS*` series republish the Treasury's own par yields, so this is a
data-pipeline consistency check, not a comparison of independent sources.

**All VaR, ES and backtest results so far use synthetic i.i.d. normal
returns.** Scripts that use synthetic data print a `SYNTHETIC DATA` banner.

---

## Architecture

```text
src/model_validation_platform/
├── market_data/
│   ├── providers/        Treasury (XML) and FRED (REST) loaders
│   ├── schemas/          canonical Pydantic schemas
│   ├── validation/       curve quality checks, Treasury vs FRED
│   └── synthetic.py      labelled synthetic data generators
├── analytics_engine/     PRIMARY models
│   ├── curves/           par-to-zero bootstrap, zero curve
│   └── fixed_income/     bond pricing and risk
├── instruments/
│   ├── fixed_income/     FixedRateBond
│   └── portfolio/        Position, Portfolio
├── risk/var/             historical, parametric, Monte Carlo VaR + ES
├── validators/           INDEPENDENT validation of primary models
│   ├── benchmarking/     QuantLib challengers and comparison logic
│   └── backtesting/      exceptions, Kupiec, Christoffersen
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

## 3. QuantLib curve challenger

An independent QuantLib bootstrap (`PiecewiseLogLinearDiscount` on synthetic
par-bond helpers) is compared node by node with the primary curve on
discount factors, zero rates and par-bond repricing. All 60 nodes pass on the
real Treasury curve of 2026-08-31 and on a synthetic flat curve (discount
factor tolerance 1e-8). The two share one stated assumption: the 6M par rate
is treated as a zero-equivalent rate.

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
$1,022,556.74. Cash-flow diagnostics showed coupons off by up to $416.67. The
cause was a 30/360 (Bond Basis) coupon day count in the challenger instead of
the contractual ACT/ACT (ISMA) coupon. Aligning the convention closed the gap
to $0.00, without widening any tolerance. A regression test reproduces both
numbers to the cent.

That earlier challenger reused the primary's discount factors, which is why
it could reach exactly $0.00.

**Current finding P1 (open): $106.46.** With a fully independent curve, the
challenger prices the same bond $106.46 higher. Tests localize the whole gap
to the primary model's time axis: its bootstrapper solves node *k* at
t = k/2 years, but its pricer reads the curve at t = days/365, so a discount
factor solved for a coupon date is read at a slightly different time. Cash
flows match exactly, and yield, duration, convexity and DV01 agree at a common
price, so the pricing formulas themselves are consistent. The fix is planned
(ROADMAP task 1.0).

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

---

## Disclaimer

Independent educational and research project. It is not affiliated with or
endorsed by MSCI, QuantLib, the Federal Reserve or the U.S. Treasury, and
uses no proprietary code or data. Public market data and open-source
libraries are used.
