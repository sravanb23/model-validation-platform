from pydantic import BaseModel, Field
import numpy as np
import pandas as pd

from model_validation_platform.instruments.portfolio import (
    Portfolio,
)


class MonteCarloVaRResult(BaseModel):
    """
    Monte Carlo portfolio VaR result.
    """

    portfolio_id: str

    confidence_level: float = Field(
        gt=0,
        lt=1,
    )

    horizon_days: int = Field(
        default=1,
        gt=0,
    )

    observation_count: int
    simulation_count: int

    var: float
    expected_shortfall: float

    mean_simulated_pnl: float
    simulated_pnl_volatility: float

    worst_loss: float
    best_pnl: float
    worst_pnl: float


class MonteCarloVaREngine:
    """
    Monte Carlo VaR using a multivariate-normal
    return model estimated from historical data.

    Version 1 assumptions:
    - linear portfolio exposures
    - multivariate-normal asset returns
    - historical sample mean/covariance
    - static positions
    """

    def __init__(
        self,
        min_observations: int = 20,
    ):
        self.min_observations = (
            min_observations
        )

    @staticmethod
    def _position_values(
        portfolio: Portfolio,
    ) -> dict[str, float]:

        values: dict[str, float] = {}

        for position in portfolio.positions:

            values[position.instrument_id] = (
                values.get(
                    position.instrument_id,
                    0.0,
                )
                + position.market_value
            )

        return values

    def calculate(
        self,
        *,
        portfolio: Portfolio,
        returns: pd.DataFrame,
        confidence_level: float = 0.99,
        simulation_count: int = 100_000,
        horizon_days: int = 1,
        random_seed: int | None = None,
    ) -> MonteCarloVaRResult:

        if not (
            0 < confidence_level < 1
        ):
            raise ValueError(
                "Confidence level must "
                "be between 0 and 1."
            )

        if simulation_count <= 0:
            raise ValueError(
                "Simulation count must "
                "be positive."
            )

        if horizon_days <= 0:
            raise ValueError(
                "Horizon days must "
                "be positive."
            )

        if returns.empty:
            raise ValueError(
                "Returns dataset is empty."
            )

        position_values = (
            self._position_values(
                portfolio
            )
        )

        instrument_ids = sorted(
            position_values
        )

        missing = (
            set(instrument_ids)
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
            returns[instrument_ids]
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
                f"received: {len(relevant_returns)}."
            )

        exposures = np.array(
            [
                position_values[
                    instrument_id
                ]
                for instrument_id
                in instrument_ids
            ],
            dtype=float,
        )

        daily_mean = (
            relevant_returns
            .mean()
            .to_numpy()
        )

        daily_covariance = (
            relevant_returns
            .cov()
            .to_numpy()
        )

        # -------------------------------------------------
        # Multi-day scaling under the IID assumption.
        #
        # mean scales linearly with time
        # covariance scales linearly with time
        # -------------------------------------------------

        horizon_mean = (
            daily_mean
            * horizon_days
        )

        horizon_covariance = (
            daily_covariance
            * horizon_days
        )

        rng = np.random.default_rng(
            random_seed
        )

        simulated_returns = (
            rng.multivariate_normal(
                mean=horizon_mean,
                cov=horizon_covariance,
                size=simulation_count,
            )
        )

        simulated_pnl = (
            simulated_returns
            @ exposures
        )

        losses = (
            -simulated_pnl
        )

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

        return MonteCarloVaRResult(
            portfolio_id=(
                portfolio.portfolio_id
            ),
            confidence_level=(
                confidence_level
            ),
            horizon_days=(
                horizon_days
            ),
            observation_count=(
                len(relevant_returns)
            ),
            simulation_count=(
                simulation_count
            ),
            var=var,
            expected_shortfall=(
                expected_shortfall
            ),
            mean_simulated_pnl=float(
                np.mean(
                    simulated_pnl
                )
            ),
            simulated_pnl_volatility=float(
                np.std(
                    simulated_pnl,
                    ddof=1,
                )
            ),
            worst_loss=float(
                np.max(
                    losses
                )
            ),
            best_pnl=float(
                np.max(
                    simulated_pnl
                )
            ),
            worst_pnl=float(
                np.min(
                    simulated_pnl
                )
            ),
        )