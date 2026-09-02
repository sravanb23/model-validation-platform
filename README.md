# Financial Model Validation & Risk Analytics Platform

An independent, Python-based financial model validation and risk analytics platform designed to reproduce core workflows used in institutional model validation: market-data controls, independent challenger models, pricing and risk analytics, portfolio VaR, statistical backtesting, regression testing, and model diagnostics.

The platform is being developed as a modular validation environment rather than a collection of standalone pricing notebooks. Primary analytical implementations are independently challenged against benchmark implementations such as QuantLib, with discrepancies investigated at the level of cash flows, conventions, curves, sensitivities, and numerical assumptions.

---

## Current Validation Metrics

| Capability | Current Result |
|---|---:|
| U.S. Treasury curve coverage | **13 tenors, 1M–30Y** |
| Treasury/FRED cross-source comparisons | **11 comparable tenors** |
| Bootstrapped zero-curve nodes | **60 nodes, 6M–30Y** |
| QuantLib curve benchmark | **60 / 60 nodes passing current validation** |
| VaR methodologies | **3** |
| Monte Carlo portfolio simulations | **100,000 scenarios/run** |
| Rolling VaR estimation window | **250 observations** |
| Statistical VaR tests | **Kupiec + Christoffersen** |
| Independent bond challenger | **QuantLib** |
| Investigated pricing discrepancy | **$585 → $0 validated difference** |

---

## Why This Project

Financial model validation requires more than implementing formulas.

A robust validation process should independently assess:

- model methodology,
- market-data quality,
- instrument conventions,
- numerical implementation,
- pricing accuracy,
- risk sensitivities,
- portfolio risk estimates,
- statistical model performance,
- model limitations,
- and discrepancies between production and challenger results.

This project therefore separates:

```text
Market Data
    ↓
Instrument Models
    ↓
Analytics Engine
    ↓
Portfolio Risk
    ↓
Independent Challenger Models
    ↓
Statistical / Regression Validation
    ↓
Diagnostics & Reporting
```

---

# Architecture

```text
src/model_validation_platform/
│
├── analytics_engine/
│   ├── curves/
│   │   ├── bootstrap.py
│   │   └── zero_curve.py
│   │
│   └── fixed_income/
│       └── bond_pricing.py
│
├── instruments/
│   ├── fixed_income/
│   │   └── bond.py
│   │
│   └── portfolio/
│       ├── position.py
│       └── portfolio.py
│
├── market_data/
│   ├── providers/
│   │   ├── base.py
│   │   ├── fred.py
│   │   └── treasury.py
│   │
│   ├── schemas/
│   └── validation/
│
├── risk/
│   ├── var/
│   │   ├── historical.py
│   │   ├── parametric.py
│   │   └── monte_carlo.py
│   │
│   └── stress/
│
├── validators/
│   ├── benchmarking/
│   │   ├── quantlib_bond.py
│   │   ├── bond_validation.py
│   │   ├── quantlib_curve.py
│   │   └── curve_validation.py
│   │
│   ├── backtesting/
│   │   ├── exceptions.py
│   │   ├── kupiec.py
│   │   ├── christoffersen.py
│   │   └── var_backtest.py
│   │
│   ├── sensitivity/
│   └── diagnostics/
│
├── database/
├── api/
├── factor_models/
├── reports/
└── xml/
```

The architecture deliberately separates **risk calculation** from **model validation**.

For example:

```text
risk/var/
```

contains VaR models, while:

```text
validators/backtesting/
```

independently evaluates whether those VaR models perform as expected.

---

# 1. Market Data Framework

The platform currently integrates two independent public interest-rate sources.

### U.S. Treasury

The Treasury provider retrieves the official Daily Treasury Par Yield Curve covering:

```text
1M
2M
3M
4M
6M
1Y
2Y
3Y
5Y
7Y
10Y
20Y
30Y
```

### FRED

The FRED provider retrieves economic and interest-rate time series through the FRED API.

Current Treasury/FRED validation maps **11 directly comparable rate tenors**.

Because publication timing can differ between data providers, validation searches for the most recent **exact common observation date** instead of incorrectly assuming both sources publish simultaneously.

---

# 2. Market Data Quality Controls

The market-data validation engine currently checks:

- curve completeness,
- required tenor coverage,
- duplicate tenors,
- stale observations,
- non-finite values,
- extreme daily movements,
- cross-source consistency,
- retrieval lineage.

Incoming observations are normalized into canonical Pydantic schemas before being consumed by analytics models.

---

# 3. Data Persistence & Lineage

SQLAlchemy-based persistence stores:

- ingestion runs,
- yield curves,
- yield-curve points,
- quality-control results,
- data-source lineage.

SQLite is currently used for local development, while the repository layer isolates persistence from the analytics code.

Repeated ingestion runs are intentionally preserved rather than overwritten so historical validation lineage can be reconstructed.

---

# 4. Treasury Curve Construction

U.S. Treasury published rates are **par yields**, not zero rates.

The platform therefore implements an independent par-to-zero bootstrapping engine.

### Current methodology

- semiannual compounding,
- 6M short-end anchor,
- semiannual bootstrap grid,
- independent interpolation of intermediate par yields,
- recursive discount-factor solution,
- zero-rate conversion.

A 30-year Treasury curve produces:

**60 semiannual zero-rate and discount-factor nodes from 6M through 30Y.**

---

# 5. Independent QuantLib Curve Challenger

Curve construction is independently benchmarked against QuantLib.

The QuantLib challenger constructs synthetic market instruments independently and bootstraps a separate term structure.

Validation compares:

- discount factors,
- zero rates,
- market-quote repricing,
- node-level tolerances.

Current benchmark:

```text
Curve Nodes:      60
Passing Nodes:    60
Failed Nodes:      0
```

The primary and challenger implementations do not share the same bootstrap implementation.

---

# 6. Fixed-Rate Bond Model

The current instrument framework supports plain-vanilla fixed-rate bonds.

The bond model includes:

- face value,
- coupon rate,
- coupon frequency,
- issue date,
- maturity date,
- currency,
- coupon schedule generation,
- end-of-month handling,
- coupon cash flows,
- principal repayment.

Special handling was implemented for end-of-month schedules to avoid date drift such as:

```text
31-Aug
→ 28-Feb
→ 28-Aug
```

when the intended contractual schedule is:

```text
31-Aug
→ 28-Feb
→ 31-Aug
```

---

# 7. Bond Pricing & Risk Analytics

The primary fixed-income analytics engine currently calculates:

- dirty price,
- price per 100,
- yield-to-maturity,
- Macaulay duration,
- modified duration,
- convexity,
- DV01.

The engine supports valuation directly from a zero-rate curve and solving yield from market price.

---

# 8. Independent Bond Validation

Bond analytics are independently challenged using QuantLib.

Validation covers:

- payment dates,
- cash-flow amounts,
- dirty price,
- yield-to-maturity,
- Macaulay duration,
- modified duration,
- convexity,
- DV01.

### Example model-validation finding

An initial benchmark produced:

```text
Primary Price:       $1,022,556.74
QuantLib Price:      $1,023,141.81
Difference:                 $585.07
```

The difference was **not resolved by widening model tolerances**.

Cash-flow-level diagnostics identified coupon differences of approximately:

```text
$416.67
```

The issue was traced to inconsistent day-count assumptions between the primary and challenger implementations.

After aligning the contractual convention:

```text
Primary Price:       $1,022,556.74
QuantLib Price:      $1,022,556.74
Validated Difference:        $0.00
```

This workflow illustrates the project's core validation philosophy:

```text
Benchmark Failure
      ↓
Reproduce
      ↓
Localize Difference
      ↓
Investigate Assumptions
      ↓
Identify Root Cause
      ↓
Correct Specification
      ↓
Regression Test
```

---

# 9. Portfolio Domain Model

The analytics architecture now supports portfolios through reusable:

- `Position`
- `Portfolio`

objects.

Portfolio functionality currently includes:

- instrument references,
- signed positions,
- long/short identification,
- market values,
- net exposure,
- gross exposure,
- position aggregation.

Risk engines consume portfolio objects rather than hard-coded individual securities.

---

# 10. Historical VaR

A one-day Historical Simulation VaR engine has been implemented.

Current version uses linear return-based portfolio P&L:

\[
P\&L_t = \sum_i V_i r_{i,t}
\]

where:

- \(V_i\) = signed position market value,
- \(r_{i,t}\) = historical instrument return.

The empirical loss distribution is then used to calculate:

- VaR,
- Expected Shortfall,
- worst historical loss,
- best/worst P&L.

Full historical instrument revaluation is part of the roadmap.

---

# 11. Parametric VaR

The platform implements variance-covariance / delta-normal VaR.

Portfolio variance is calculated from:

\[
\sigma_P^2 = V^T \Sigma V
\]

where:

- \(V\) = exposure vector,
- \(\Sigma\) = historical covariance matrix.

Current analytics include:

- portfolio mean P&L,
- portfolio volatility,
- parametric VaR,
- normal-theory Expected Shortfall,
- Marginal VaR,
- Component VaR,
- percentage contribution to VaR.

Component VaR follows Euler decomposition so instrument contributions reconcile to total portfolio VaR.

---

# 12. Monte Carlo VaR

Monte Carlo simulation generates correlated portfolio return scenarios using a multivariate-normal model estimated from historical returns.

Current capabilities include:

- historical mean estimation,
- covariance estimation,
- correlated return simulation,
- configurable confidence level,
- configurable horizon,
- deterministic random seeds,
- empirical VaR,
- empirical Expected Shortfall.

Typical regression/demo runs use:

```text
100,000 correlated portfolio scenarios
```

per calculation.

Current Monte Carlo VaR intentionally shares the normality and covariance assumptions of Parametric VaR so the two methodologies can be compared.

Future versions will introduce:

- Student-t innovations,
- fat-tailed distributions,
- empirical residual resampling,
- risk-factor simulation,
- nonlinear full portfolio revaluation.

---

# 13. Expected Shortfall

Expected Shortfall is calculated alongside VaR across:

- Historical Simulation,
- Parametric VaR,
- Monte Carlo VaR.

This allows the platform to evaluate not only the VaR threshold but also the severity of losses beyond that threshold.

---

# 14. VaR Statistical Backtesting

VaR forecasts are evaluated against realized portfolio P&L using rolling out-of-sample testing.

The workflow deliberately avoids look-ahead bias:

```text
Previous 250 observations
          ↓
Estimate VaR
          ↓
Forecast next-day risk
          ↓
Observe next-day P&L
          ↓
Record exception
          ↓
Roll forward one day
```

A VaR exception occurs when:

\[
Realized\ Loss_t > VaR_t
\]

---

# 15. Kupiec Proportion-of-Failures Test

The Kupiec POF test evaluates whether the observed VaR exception frequency is statistically consistent with the expected exception probability.

For a 99% VaR model:

\[
P(Exception)=1\%
\]

The framework calculates:

- observed exception probability,
- expected exception probability,
- likelihood-ratio statistic,
- p-value,
- PASS / FAIL decision.

---

# 16. Christoffersen Independence Test

Correct exception frequency alone does not establish a well-performing VaR model.

The Christoffersen test evaluates whether exceptions cluster through time.

The platform calculates transitions:

```text
0 → 0
0 → 1
1 → 0
1 → 1
```

and compares conditional breach probabilities to determine whether exceptions appear statistically independent.

This helps identify models that may fail to respond appropriately to volatility regime changes.

---

# Validation Philosophy

The project follows several principles intended to mirror independent model-validation work.

### Independence

Where practical, challenger implementations should not reuse the same internal implementation as the primary model.

### Reconciliation before tolerance changes

A model discrepancy should be investigated before tolerances are widened.

### Convention-level diagnostics

Differences may result from:

- day-count conventions,
- payment calendars,
- business-day adjustments,
- compounding,
- settlement conventions,
- interpolation,
- market-data timing,
- schedule construction,
- numerical methods.

### Out-of-sample validation

Risk models should be evaluated using information available at the time a forecast would actually have been produced.

### Reproducibility

Validation results should be:

- deterministic where appropriate,
- unit tested,
- version controlled,
- traceable to data and model inputs.

---

# Technology Stack

### Core

- Python 3.11
- NumPy
- Pandas
- SciPy
- Pydantic

### Financial Analytics

- QuantLib

### Data

- FRED API
- U.S. Treasury XML
- SQLAlchemy
- SQLite

### Application Layer

- FastAPI
- Uvicorn

### Testing

- pytest
- pytest-cov

### Engineering

- Git
- modular `src/` package architecture
- environment-based configuration
- reproducible dependency management

---

# Running the Project

## Clone

```bash
git clone https://github.com/YOUR_USERNAME/model-validation-platform.git
cd model-validation-platform
```

## Create a virtual environment

```bash
python -m venv .venv
```

### Windows

```powershell
.venv\Scripts\Activate.ps1
```

### Linux/macOS

```bash
source .venv/bin/activate
```

## Install dependencies

```bash
pip install -r requirements.txt
```

---

# Configuration

Create:

```text
.env
```

from:

```text
.env.example
```

Example:

```text
FRED_API_KEY=your_fred_api_key
DATABASE_URL=sqlite:///./data/model_validation.db
```

The real `.env` file is excluded from version control.

---

# Run Tests

```bash
pytest
```

---

# Example Analytics Runs

### Initialize database

```bash
python scripts/init_database.py
```

### Persist Treasury curve and quality results

```bash
python scripts/persist_treasury_quality.py
```

### Bootstrap Treasury zero curve

```bash
python scripts/bootstrap_treasury_curve.py
```

### Analyze a bond using the Treasury curve

```bash
python scripts/analyze_bond_with_treasury.py
```

### Validate Treasury curve against QuantLib

```bash
python scripts/validate_treasury_bootstrap_quantlib.py
```

### Compare VaR methodologies

```bash
python scripts/compare_var_methods.py
```

### Run rolling Historical VaR backtest

```bash
python scripts/backtest_historical_var.py
```

---

# Development Roadmap

The existing platform establishes the core market-data, curve, fixed-income, portfolio-risk, challenger-model, and statistical-validation architecture.

The next development phases will expand it into a broader multi-asset validation environment.

### Multi-Asset Pricing

Planned instrument coverage:

- interest-rate swaps,
- cash equities,
- European equity options,
- FX forwards,
- futures.

Planned analytics include:

- swap NPV and par rates,
- PV01/DV01,
- Black-Scholes option pricing,
- implied volatility,
- Delta,
- Gamma,
- Vega,
- Theta,
- Rho,
- FX forward valuation,
- futures fair value.

### Sensitivity Validation

Analytical sensitivities will be independently benchmarked using finite-difference methods.

Examples:

\[
\Delta \approx
\frac{V(S+h)-V(S-h)}{2h}
\]

and:

\[
DV01 \approx V(r)-V(r+1bp)
\]

### Full-Revaluation Historical VaR

Historical market-factor shocks will be applied to current market conditions and instruments will be repriced under each historical scenario.

### Full-Revaluation Monte Carlo

Simulated market states will eventually drive complete instrument repricing rather than linear exposure approximations.

### Stress Testing

Planned scenarios include:

- parallel rate shocks,
- curve steepeners,
- curve flatteners,
- key-rate shocks,
- equity shocks,
- volatility shocks,
- FX shocks,
- combined risk-off scenarios,
- historical crisis scenarios.

### Factor Risk

A public-data **Barra-style** multi-factor framework is planned for:

- Market,
- Size,
- Value,
- Momentum,
- Quality,
- Volatility,
- Industry,
- selected macro factors.

Planned analytics include:

\[
\Sigma = BFB^T + D
\]

with:

- factor exposures,
- factor covariance,
- specific risk,
- portfolio factor risk,
- risk contribution,
- risk attribution.

This project does **not** attempt to reproduce proprietary MSCI Barra datasets or proprietary model specifications.

### XML Analytics Interface

A planned XML request layer will support batch valuation and risk execution such as:

```xml
<RiskRequest>
    <Portfolio id="PORT_001"/>

    <Analytics>
        <Price/>
        <DV01/>
        <VaR confidence="0.99"/>
        <ExpectedShortfall confidence="0.99"/>
        <Stress scenario="RATES_UP_200BP"/>
    </Analytics>
</RiskRequest>
```

### Automated Regression Framework

The validation framework will ultimately execute large parameterized matrices across:

```text
Instrument
× Market State
× Scenario
× Analytics Metric
× Challenger Model
```

with automated:

- tolerance evaluation,
- PASS / FAIL classification,
- discrepancy diagnostics,
- regression history,
- validation reporting.

### Portfolio Optimization

Planned capabilities include:

- minimum variance,
- maximum Sharpe,
- target return,
- position constraints,
- factor constraints,
- tracking-error constraints.

### CI/CD

Automated pipelines will eventually execute:

```text
Build
  ↓
Unit Tests
  ↓
Market Data Tests
  ↓
Pricing Regression
  ↓
Risk Regression
  ↓
Model Validation
  ↓
Coverage
  ↓
Validation Artifacts
```

---

# Target End State

The intended end-state is a reusable **multi-asset financial model validation and risk analytics platform** covering:

```text
Market Data Validation
        ↓
Curve Construction
        ↓
Multi-Asset Valuation
        ↓
Sensitivity Analytics
        ↓
Portfolio VaR / Expected Shortfall
        ↓
Statistical Backtesting
        ↓
Stress Testing
        ↓
Factor Risk & Attribution
        ↓
Independent Challenger Models
        ↓
XML Batch Analytics
        ↓
Large-Scale Regression Testing
        ↓
Validation Reporting
```

The goal is not to reproduce any proprietary commercial risk platform.

The goal is to demonstrate how independent financial model validation can be engineered across **data, models, numerical implementation, risk measurement, statistical testing, benchmarking, diagnostics, and automated regression workflows**.

---

## Disclaimer

This project is an independent educational and research implementation.

It is not affiliated with, endorsed by, or based on proprietary code or datasets from MSCI, QuantLib, the Federal Reserve, or the U.S. Treasury.

Publicly available market data and open-source libraries are used where applicable.