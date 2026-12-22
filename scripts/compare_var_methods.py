from model_validation_platform.market_data.synthetic import (
    print_synthetic_banner,
    synthetic_normal_returns,
)
from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.risk.var.historical import (
    HistoricalVaREngine,
)
from model_validation_platform.risk.var.parametric import (
    ParametricVaREngine,
)
from model_validation_platform.risk.var.monte_carlo import (
    MonteCarloVaREngine,
)


portfolio = Portfolio(
    portfolio_id="PORT_VAR_COMPARISON",
    positions=[
        Position(
            position_id="POS_5Y",
            instrument_id="BOND_5Y",
            quantity=1,
            market_value=1_000_000.0,
        ),
        Position(
            position_id="POS_10Y",
            instrument_id="BOND_10Y",
            quantity=1,
            market_value=750_000.0,
        ),
        Position(
            position_id="POS_EQ",
            instrument_id="EQUITY_INDEX",
            quantity=1,
            market_value=500_000.0,
        ),
    ],
)


observations = 1000

returns = synthetic_normal_returns(
    assets={
        "BOND_5Y": (0.0001, 0.004),
        "BOND_10Y": (0.0001, 0.006),
        "EQUITY_INDEX": (0.0003, 0.012),
    },
    observations=observations,
    seed=42,
)

print_synthetic_banner(
    "i.i.d. normal returns and a made-up 3-asset portfolio"
)
print(returns.attrs["source"])


historical = (
    HistoricalVaREngine(
        min_observations=250
    )
    .calculate(
        portfolio=portfolio,
        returns=returns,
        confidence_level=0.99,
    )
)


parametric = (
    ParametricVaREngine(
        min_observations=250
    )
    .calculate(
        portfolio=portfolio,
        returns=returns,
        confidence_level=0.99,
    )
)

monte_carlo = (
    MonteCarloVaREngine(
        min_observations=250
    )
    .calculate(
        portfolio=portfolio,
        returns=returns,
        confidence_level=0.99,
        simulation_count=100_000,
        random_seed=42,
    )
)

print()
print("PORTFOLIO VaR METHOD COMPARISON")
print("=" * 65)

print(
    f"Portfolio:        "
    f"{portfolio.portfolio_id}"
)

print(
    f"Gross Exposure:   "
    f"${portfolio.gross_exposure:,.2f}"
)

print(
    f"Observations:     "
    f"{observations}"
)

print()

print(
    f"{'Method':<20}"
    f"{'99% VaR':>18}"
    f"{'Expected Shortfall':>22}"
)

print("-" * 60)

print(
    f"{'Historical':<20}"
    f"${historical.var:>17,.2f}"
    f"${historical.expected_shortfall:>21,.2f}"
)

print(
    f"{'Parametric':<20}"
    f"${parametric.var:>17,.2f}"
    f"${parametric.expected_shortfall:>21,.2f}"
)

print(
    f"{'Monte Carlo':<20}"
    f"${monte_carlo.var:>17,.2f}"
    f"${monte_carlo.expected_shortfall:>21,.2f}"
)

print()
print(
    f"Parametric Daily Volatility: "
    f"${parametric.portfolio_volatility:,.2f}"
)

print()

print("PARAMETRIC COMPONENT VaR")
print("-" * 65)

print(
    f"{'Instrument':<20}"
    f"{'Exposure':>16}"
    f"{'Component VaR':>18}"
    f"{'Contribution':>14}"
)

print("-" * 68)

for component in parametric.components:

    print(
        f"{component.instrument_id:<20}"
        f"${component.market_value:>15,.2f}"
        f"${component.component_var:>17,.2f}"
        f"{component.contribution_percent:>13.2f}%"
    )