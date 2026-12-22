"""
Rolling backtest of all three VaR methods at 99% and 97.5% (tasks 1.1-1.3, 1.5).

SYNTHETIC DATA: i.i.d. normal returns and a made-up 2-asset portfolio (the
same data as scripts/backtest_historical_var.py). Results show the pipeline
works; they say nothing about real markets.

Each forecast uses the 250 rows strictly before its date. Position values
are fixed. Monte Carlo uses 100,000 simulations and a per-date seed.
Judging (exceptions, Kupiec, Christoffersen independence and conditional
coverage) is done by validators/backtesting.

tests/unit/test_backtest_var_methods_script.py runs this script and checks
its table.

Runtime: about 20 seconds, mostly Monte Carlo.
"""

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.market_data.synthetic import (
    print_synthetic_banner,
    synthetic_normal_returns,
)
from model_validation_platform.risk.var.rolling import (
    VAR_METHODS,
    RollingVaRForecaster,
)
from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
)


SIGNIFICANCE_LEVEL = 0.05

portfolio = Portfolio(
    portfolio_id="PORT_VAR_BACKTEST",
    positions=[
        Position(position_id="POS_A", instrument_id="ASSET_A",
                 quantity=1, market_value=1_000_000.0),
        Position(position_id="POS_B", instrument_id="ASSET_B",
                 quantity=1, market_value=750_000.0),
    ],
)

returns = synthetic_normal_returns(
    assets={
        "ASSET_A": (0.0001, 0.01),
        "ASSET_B": (0.0001, 0.015),
    },
    observations=1000,
    seed=42,
    start="2022-01-03",
)

print_synthetic_banner(
    "i.i.d. normal returns and a made-up 2-asset portfolio"
)
print(returns.attrs["source"])

forecaster = RollingVaRForecaster()  # 250 rows, 99% and 97.5%, 100K sims

print()
print(
    f"Window: {forecaster.window} rows | Levels: "
    + ", ".join(f"{level:.1%}" for level in forecaster.confidence_levels)
    + f" | Monte Carlo: {forecaster.simulation_count:,} simulations, "
    f"base seed {forecaster.base_seed} (per-date seeds)"
)
print()

header = (
    f"{'Method':<12} {'Level':>6} {'Obs':>5} {'Exp':>6} {'Exc':>4} "
    f"{'Kupiec LR':>10} {'p':>7} {'':>4} "
    f"{'Christ. LR':>10} {'p':>7} {'':>4} "
    f"{'CC LR':>10} {'p':>7} {'':>4} "
    f"{'Mean VaR':>10} {'Mean ES':>10} {'ES>=VaR':>8}"
)
print(header)
print("-" * len(header))

warnings = []

for method in VAR_METHODS:
    run = forecaster.run(portfolio=portfolio, returns=returns, method=method)

    for result in run.results:
        backtest = VaRBacktester().run(
            model_name=method,
            realized_pnl=result.realized_pnl_series(),
            var_forecasts=result.var_series(),
            confidence_level=result.confidence_level,
            significance_level=SIGNIFICANCE_LEVEL,
        )

        var = result.var_series()
        es = result.expected_shortfall_series()

        warnings += [
            f"{method} {result.confidence_level:.1%}: {text}"
            for text in backtest.warnings
        ]

        print(
            f"{method:<12} {result.confidence_level:>6.1%} "
            f"{backtest.exceptions.observation_count:>5} "
            f"{backtest.exceptions.expected_exception_count:>6.2f} "
            f"{backtest.exceptions.actual_exception_count:>4} "
            f"{backtest.kupiec.likelihood_ratio:>10.6f} "
            f"{backtest.kupiec.p_value:>7.4f} "
            f"{'PASS' if backtest.kupiec.passed else 'FAIL':>4} "
            f"{backtest.christoffersen.likelihood_ratio:>10.6f} "
            f"{backtest.christoffersen.p_value:>7.4f} "
            f"{'PASS' if backtest.christoffersen.passed else 'FAIL':>4} "
            f"{backtest.conditional_coverage.likelihood_ratio:>10.6f} "
            f"{backtest.conditional_coverage.p_value:>7.4f} "
            f"{'PASS' if backtest.conditional_coverage.passed else 'FAIL':>4} "
            f"{var.mean():>10,.0f} {es.mean():>10,.0f} "
            f"{'yes' if (es >= var).all() else 'NO':>8}"
        )

print()
print("Warnings: " + ("none" if not warnings else ""))
for text in warnings:
    print(f"  - {text}")

print()
print(
    f"Tests at {SIGNIFICANCE_LEVEL:.0%} significance. Kupiec: exception "
    "count vs expected (1 df). Christoffersen: independence (clustering) "
    "of exceptions (1 df). CC: conditional coverage, LR_uc + LR_ind (2 df)."
)
