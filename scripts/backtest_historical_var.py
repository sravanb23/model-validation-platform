from model_validation_platform.market_data.synthetic import (
    print_synthetic_banner,
    synthetic_normal_returns,
)
from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.risk.var.rolling import (
    RollingVaRForecaster,
)
from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
)


# -------------------------------------------------
# Portfolio
# -------------------------------------------------

portfolio = Portfolio(
    portfolio_id="PORT_VAR_BACKTEST",
    positions=[
        Position(
            position_id="POS_A",
            instrument_id="ASSET_A",
            quantity=1,
            market_value=1_000_000.0,
        ),

        Position(
            position_id="POS_B",
            instrument_id="ASSET_B",
            quantity=1,
            market_value=750_000.0,
        ),
    ],
)


# -------------------------------------------------
# Synthetic history for engine validation
#
# Later this becomes actual historical
# market data.
# -------------------------------------------------

observation_count = 1000

returns = synthetic_normal_returns(
    assets={
        "ASSET_A": (0.0001, 0.01),
        "ASSET_B": (0.0001, 0.015),
    },
    observations=observation_count,
    seed=42,
    start="2022-01-03",
)

print_synthetic_banner(
    "i.i.d. normal returns and a made-up 2-asset portfolio"
)
print(returns.attrs["source"])


# -------------------------------------------------
# Rolling VaR forecasts (library: risk/var/rolling.py)
#
# Each forecast uses only the 250 rows strictly
# BEFORE its date; P&L uses fixed position values.
# -------------------------------------------------

window = 250

confidence_level = 0.99


rolling = RollingVaRForecaster(
    window=window,
    confidence_levels=(confidence_level,),
).run(
    portfolio=portfolio,
    returns=returns,
    method="historical",
).at(confidence_level)


var_series = rolling.var_series()

pnl_series = rolling.realized_pnl_series()


# -------------------------------------------------
# Statistical validation
# -------------------------------------------------

backtest = VaRBacktester().run(
    model_name="Historical VaR",
    realized_pnl=pnl_series,
    var_forecasts=var_series,
    confidence_level=confidence_level,
    significance_level=0.05,
)


# -------------------------------------------------
# Report
# -------------------------------------------------

print()
print("HISTORICAL VaR BACKTEST")
print("=" * 65)

print(
    f"Model:                 "
    f"{backtest.model_name}"
)

print(
    f"Confidence Level:      "
    f"{backtest.confidence_level * 100:.2f}%"
)

print(
    f"Rolling Window:        "
    f"{window} days"
)

print(
    f"Backtest Observations: "
    f"{backtest.exceptions.observation_count}"
)

print()

print("EXCEPTION ANALYSIS")
print("-" * 45)

print(
    f"Expected Exceptions:   "
    f"{backtest.exceptions.expected_exception_count:.2f}"
)

print(
    f"Actual Exceptions:     "
    f"{backtest.exceptions.actual_exception_count}"
)

print(
    f"Observed Rate:         "
    f"{backtest.exceptions.actual_exception_rate * 100:.4f}%"
)

print()

print("KUPIEC POF TEST")
print("-" * 45)

print(
    f"LR Statistic:          "
    f"{backtest.kupiec.likelihood_ratio:.6f}"
)

print(
    f"P-Value:               "
    f"{backtest.kupiec.p_value:.6f}"
)

print(
    "Status:                "
    + (
        "PASS"
        if backtest.kupiec.passed
        else "FAIL"
    )
)

print()

print(
    "CHRISTOFFERSEN INDEPENDENCE TEST"
)

print("-" * 45)

print(
    f"N00:                   "
    f"{backtest.christoffersen.n00}"
)

print(
    f"N01:                   "
    f"{backtest.christoffersen.n01}"
)

print(
    f"N10:                   "
    f"{backtest.christoffersen.n10}"
)

print(
    f"N11:                   "
    f"{backtest.christoffersen.n11}"
)

print()

print(
    f"LR Statistic:          "
    f"{backtest.christoffersen.likelihood_ratio:.6f}"
)

print(
    f"P-Value:               "
    f"{backtest.christoffersen.p_value:.6f}"
)

print(
    "Status:                "
    + (
        "PASS"
        if backtest.christoffersen.passed
        else "FAIL"
    )
)

print()

print("=" * 65)

print(
    "OVERALL VaR VALIDATION: "
    + (
        "PASS"
        if backtest.overall_passed
        else "FAIL"
    )
)