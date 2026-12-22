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


# -------------------------------------------------
# Demo portfolio
# -------------------------------------------------

portfolio = Portfolio(
    portfolio_id="PORT_001",
    name="Historical VaR Demo Portfolio",
    positions=[
        Position(
            position_id="POS_001",
            instrument_id="BOND_5Y",
            quantity=1,
            market_value=1_000_000.0,
        ),
        Position(
            position_id="POS_002",
            instrument_id="BOND_10Y",
            quantity=1,
            market_value=750_000.0,
        ),
        Position(
            position_id="POS_003",
            instrument_id="EQUITY_INDEX",
            quantity=1,
            market_value=500_000.0,
        ),
    ],
)


# -------------------------------------------------
# Synthetic return history
#
# Temporary only.
# We will replace this with actual market-data
# history after validating the engine itself.
# -------------------------------------------------

observation_count = 500

returns = synthetic_normal_returns(
    assets={
        "BOND_5Y": (0.0001, 0.004),
        "BOND_10Y": (0.0001, 0.006),
        "EQUITY_INDEX": (0.0003, 0.012),
    },
    observations=observation_count,
    seed=42,
)

print_synthetic_banner(
    "i.i.d. normal returns and a made-up 3-asset portfolio"
)
print(returns.attrs["source"])


# -------------------------------------------------
# Historical VaR
# -------------------------------------------------

engine = HistoricalVaREngine(
    min_observations=250
)

result = engine.calculate(
    portfolio=portfolio,
    returns=returns,
    confidence_level=0.99,
)


# -------------------------------------------------
# Report
# -------------------------------------------------

print()
print(
    "HISTORICAL PORTFOLIO VaR"
)
print("=" * 55)

print(
    f"Portfolio:          "
    f"{portfolio.portfolio_id}"
)

print(
    f"Positions:          "
    f"{portfolio.position_count}"
)

print(
    f"Net Exposure:       "
    f"${portfolio.net_exposure:,.2f}"
)

print(
    f"Gross Exposure:     "
    f"${portfolio.gross_exposure:,.2f}"
)

print(
    f"Observations:       "
    f"{result.observation_count}"
)

print()

print(
    f"Confidence Level:   "
    f"{result.confidence_level * 100:.2f}%"
)

print(
    f"1-Day VaR:          "
    f"${result.var:,.2f}"
)

print(
    f"Expected Shortfall: "
    f"${result.expected_shortfall:,.2f}"
)

print()

print(
    f"Worst Historical "
    f"Loss: ${result.worst_loss:,.2f}"
)

print(
    f"Worst P&L:          "
    f"${result.worst_pnl:,.2f}"
)

print(
    f"Best P&L:           "
    f"${result.best_pnl:,.2f}"
)