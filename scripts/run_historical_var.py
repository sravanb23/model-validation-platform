import numpy as np
import pandas as pd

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

rng = np.random.default_rng(
    seed=42
)

observation_count = 500


returns = pd.DataFrame(
    {
        "BOND_5Y": rng.normal(
            0.0001,
            0.004,
            observation_count,
        ),

        "BOND_10Y": rng.normal(
            0.0001,
            0.006,
            observation_count,
        ),

        "EQUITY_INDEX": rng.normal(
            0.0003,
            0.012,
            observation_count,
        ),
    }
)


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