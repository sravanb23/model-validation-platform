from pydantic import BaseModel, Field
import numpy as np
import pandas as pd

from model_validation_platform.instruments.portfolio import (
    Portfolio,
)


class HistoricalVaRResult(BaseModel):
    """
    Result from historical return-based VaR.
    """

    portfolio_id: str

    confidence_level: float = Field(
        gt=0,
        lt=1,
    )

    horizon_days: int = 1

    observation_count: int

    var: float
    expected_shortfall: float

    worst_loss: float
    best_pnl: float
    worst_pnl: float


class HistoricalVaREngine:
    """
    Historical simulation VaR using realized
    instrument return histories.

    Version 1:
    - 1-day horizon
    - linear P&L approximation
    - signed position market values
    """

    def __init__(
        self,
        min_observations: int = 20,
    ):
        self.min_observations = (
            min_observations
        )

    def calculate(
        self,
        *,
        portfolio: Portfolio,
        returns: pd.DataFrame,
        confidence_level: float = 0.99,
    ) -> HistoricalVaRResult:

        if not (
            0 < confidence_level < 1
        ):
            raise ValueError(
                "Confidence level must "
                "be between 0 and 1."
            )

        if returns.empty:
            raise ValueError(
                "Returns dataset is empty."
            )

        required_instruments = {
            position.instrument_id
            for position in portfolio.positions
        }

        missing = (
            required_instruments
            - set(returns.columns)
        )

        if missing:
            raise ValueError(
                "Missing historical returns for: "
                + ", ".join(
                    sorted(missing)
                )
            )

        relevant_returns = (
            returns[
                sorted(
                    required_instruments
                )
            ]
            .dropna()
        )

        if (
            len(relevant_returns)
            < self.min_observations
        ):
            raise ValueError(
                "Insufficient historical "
                "observations. "
                f"Required: {self.min_observations}, "
                f"received: "
                f"{len(relevant_returns)}."
            )

        position_values: dict[str, float] = {}

        for position in portfolio.positions:
            position_values[position.instrument_id] = (
                position_values.get(
                    position.instrument_id,
                    0.0,
                )
                + position.market_value
            )

        portfolio_pnl = pd.Series(
            0.0,
            index=relevant_returns.index,
        )

        for (
            instrument_id,
            market_value,
        ) in position_values.items():

            portfolio_pnl += (
                relevant_returns[
                    instrument_id
                ]
                * market_value
            )

        losses = (
            -portfolio_pnl
        ).to_numpy()

        var = float(
            np.quantile(
                losses,
                confidence_level,
                method="higher",
            )
        )

        tail_losses = losses[
            losses >= var
        ]

        expected_shortfall = float(
            np.mean(
                tail_losses
            )
        )

        return HistoricalVaRResult(
            portfolio_id=(
                portfolio.portfolio_id
            ),
            confidence_level=(
                confidence_level
            ),
            horizon_days=1,
            observation_count=(
                len(relevant_returns)
            ),
            var=var,
            expected_shortfall=(
                expected_shortfall
            ),
            worst_loss=float(
                np.max(losses)
            ),
            best_pnl=float(
                portfolio_pnl.max()
            ),
            worst_pnl=float(
                portfolio_pnl.min()
            ),
        )