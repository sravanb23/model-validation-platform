from pydantic import BaseModel, Field
import numpy as np
import pandas as pd
from scipy.stats import norm

from model_validation_platform.instruments.portfolio import (
    Portfolio,
)


class ComponentVaR(BaseModel):
    instrument_id: str

    market_value: float

    marginal_var: float
    component_var: float

    contribution_percent: float


class ParametricVaRResult(BaseModel):
    portfolio_id: str

    confidence_level: float = Field(
        gt=0,
        lt=1,
    )

    horizon_days: int = 1

    observation_count: int

    portfolio_mean_pnl: float
    portfolio_volatility: float

    var: float
    expected_shortfall: float

    components: list[ComponentVaR]


class ParametricVaREngine:
    """
    Delta-normal / variance-covariance VaR.

    Version 1 assumptions:
    - asset returns are approximately multivariate normal
    - position exposures are linear
    - historical sample covariance is used
    - one-day holding period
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
    ) -> ParametricVaRResult:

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

        mean_returns = (
            relevant_returns
            .mean()
            .to_numpy()
        )

        covariance_matrix = (
            relevant_returns
            .cov()
            .to_numpy()
        )

        mean_pnl = float(
            exposures @ mean_returns
        )

        variance = float(
            exposures
            @ covariance_matrix
            @ exposures
        )

        # Protect against tiny negative values
        # caused by floating-point arithmetic.
        variance = max(
            variance,
            0.0,
        )

        volatility = float(
            np.sqrt(
                variance
            )
        )

        if volatility == 0:
            raise ValueError(
                "Portfolio volatility is zero."
            )

        z_score = float(
            norm.ppf(
                confidence_level
            )
        )

        # Loss-based VaR:
        #
        # L = -P&L
        #
        # VaR_alpha = z * sigma - mean_P&L
        var = (
            z_score
            * volatility
            - mean_pnl
        )

        # Normal-theory Expected Shortfall
        expected_shortfall = (
            volatility
            * norm.pdf(z_score)
            / (
                1.0
                - confidence_level
            )
            - mean_pnl
        )

        covariance_times_exposure = (
            covariance_matrix
            @ exposures
        )

        components: list[
            ComponentVaR
        ] = []

        for index, instrument_id in enumerate(
            instrument_ids
        ):

            # Marginal VaR with respect to a
            # one-dollar change in exposure.
            marginal_var = (
                z_score
                * covariance_times_exposure[index]
                / volatility
                - mean_returns[index]
            )

            component_var = (
                exposures[index]
                * marginal_var
            )

            contribution_percent = (
                component_var
                / var
                * 100.0
                if var != 0
                else 0.0
            )

            components.append(
                ComponentVaR(
                    instrument_id=(
                        instrument_id
                    ),
                    market_value=(
                        exposures[index]
                    ),
                    marginal_var=(
                        float(
                            marginal_var
                        )
                    ),
                    component_var=(
                        float(
                            component_var
                        )
                    ),
                    contribution_percent=(
                        float(
                            contribution_percent
                        )
                    ),
                )
            )

        return ParametricVaRResult(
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
            portfolio_mean_pnl=(
                mean_pnl
            ),
            portfolio_volatility=(
                volatility
            ),
            var=float(var),
            expected_shortfall=float(
                expected_shortfall
            ),
            components=components,
        )