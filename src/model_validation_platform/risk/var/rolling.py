"""
Rolling-window VaR and Expected Shortfall forecasts, with no look-ahead.

For each forecast date *t* the forecaster:

1. takes the ``window`` usable return rows strictly before *t* (default 250),
2. calls one of the three primary engines (historical, parametric,
   Monte Carlo) on that window, unchanged, for every confidence level,
3. records the realized P&L on *t* from the same fixed position values.

This module only *computes*. Judging the forecasts (exceptions, Kupiec,
Christoffersen) stays in ``validators/backtesting``: pass
``RollingVaRResult.realized_pnl_series()`` and ``var_series()`` to
``VaRBacktester``.

Conventions and assumptions (task 1.1 decisions, 2026-12-22):

- **Static exposures.** Position market values are held fixed over the
  whole run. Realized P&L on *t* = sum(market value x return on *t*), the
  same linear P&L the engines use. This isolates the model from trading.
- **Fixed sliding window** of ``window`` rows, not an expanding one.
- **Usable rows.** A row is usable when every instrument in the portfolio
  has a finite return. Unusable rows are skipped entirely: they are neither
  in any window nor a forecast date. Windows count usable rows, not
  calendar days. With fewer than ``window + 1`` usable rows the run fails
  with a message giving the counts.
- **Confidence levels** default to 99% and 97.5%. Each level is a separate
  engine call on the same window.
- **Monte Carlo** defaults to 100,000 simulations. Each forecast date gets
  its own seed derived only from ``(base_seed, calendar date)`` with
  ``np.random.SeedSequence``, so a date's forecast is reproducible on its
  own and does not change if earlier history is added or removed (as long
  as its window is the same). Both confidence levels on a date use the same
  seed, hence the same simulated draws. The seed is stored on each
  forecast, so a single date can be re-run directly with
  ``MonteCarloVaREngine``.

VaR and ES are positive loss amounts; P&L is signed (loss < 0).
"""

from datetime import datetime
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from model_validation_platform.instruments.portfolio import Portfolio
from model_validation_platform.market_data.synthetic import (
    SOURCE_ATTR,
    is_synthetic,
)
from model_validation_platform.risk.var.historical import (
    HistoricalVaREngine,
)
from model_validation_platform.risk.var.monte_carlo import (
    MonteCarloVaREngine,
)
from model_validation_platform.risk.var.parametric import (
    ParametricVaREngine,
)


VaRMethod = Literal["historical", "parametric", "monte_carlo"]

VAR_METHODS: tuple[str, ...] = ("historical", "parametric", "monte_carlo")

DEFAULT_WINDOW = 250
DEFAULT_CONFIDENCE_LEVELS: tuple[float, ...] = (0.99, 0.975)
DEFAULT_SIMULATION_COUNT = 100_000
DEFAULT_BASE_SEED = 0


class RollingForecast(BaseModel):
    """One out-of-sample forecast and the P&L realized on its date."""

    forecast_date: datetime
    window_start: datetime
    window_end: datetime
    observation_count: int

    var: float
    expected_shortfall: float
    realized_pnl: float

    random_seed: int | None = None


class RollingVaRResult(BaseModel):
    """Rolling forecasts for one method at one confidence level."""

    method: VaRMethod
    portfolio_id: str
    confidence_level: float = Field(gt=0, lt=1)
    window: int

    simulation_count: int | None = None
    base_seed: int | None = None

    total_rows: int
    usable_rows: int
    dropped_rows: int

    synthetic: bool
    source: str | None = None

    forecasts: list[RollingForecast]

    def _series(self, field: str, name: str) -> pd.Series:
        return pd.Series(
            [getattr(forecast, field) for forecast in self.forecasts],
            index=pd.DatetimeIndex(
                [forecast.forecast_date for forecast in self.forecasts]
            ),
            name=name,
        )

    def var_series(self) -> pd.Series:
        return self._series("var", "VaR")

    def expected_shortfall_series(self) -> pd.Series:
        return self._series("expected_shortfall", "ES")

    def realized_pnl_series(self) -> pd.Series:
        return self._series("realized_pnl", "PnL")


class RollingVaRRun(BaseModel):
    """All confidence levels of one rolling run of one method."""

    method: VaRMethod
    portfolio_id: str
    window: int
    results: list[RollingVaRResult]

    def at(self, confidence_level: float) -> RollingVaRResult:
        for result in self.results:
            if np.isclose(result.confidence_level, confidence_level):
                return result

        raise KeyError(
            f"No results at confidence level {confidence_level}."
        )


def per_date_seed(base_seed: int, forecast_date) -> int:
    """
    Seed for one forecast date, derived only from ``base_seed`` and the
    calendar date (via ``np.random.SeedSequence``).
    """

    if base_seed < 0:
        raise ValueError("Base seed must be non-negative.")

    ordinal = pd.Timestamp(forecast_date).date().toordinal()

    return int(
        np.random.SeedSequence([base_seed, ordinal]).generate_state(1)[0]
    )


def _position_values(portfolio: Portfolio) -> dict[str, float]:
    values: dict[str, float] = {}

    for position in portfolio.positions:
        values[position.instrument_id] = (
            values.get(position.instrument_id, 0.0) + position.market_value
        )

    return values


class RollingVaRForecaster:
    """
    Rolling out-of-sample VaR / ES forecaster over the three primary engines.
    See the module docstring for the conventions.
    """

    def __init__(
        self,
        *,
        window: int = DEFAULT_WINDOW,
        confidence_levels: tuple[float, ...] = DEFAULT_CONFIDENCE_LEVELS,
        simulation_count: int = DEFAULT_SIMULATION_COUNT,
        base_seed: int = DEFAULT_BASE_SEED,
    ):
        if isinstance(window, bool) or not isinstance(window, int):
            raise ValueError("Window must be an integer.")

        if window < 2:
            raise ValueError("Window must be at least 2 rows.")

        levels = tuple(float(level) for level in confidence_levels)

        if not levels:
            raise ValueError("At least one confidence level is required.")

        for level in levels:
            if not 0 < level < 1:
                raise ValueError(
                    "Confidence levels must be between 0 and 1."
                )

        if len(set(levels)) != len(levels):
            raise ValueError("Confidence levels must be unique.")

        if simulation_count <= 0:
            raise ValueError("Simulation count must be positive.")

        if base_seed < 0:
            raise ValueError("Base seed must be non-negative.")

        self.window = window
        self.confidence_levels = levels
        self.simulation_count = simulation_count
        self.base_seed = base_seed

    def _usable_returns(
        self,
        returns: pd.DataFrame,
        instrument_ids: list[str],
    ) -> tuple[pd.DataFrame, int]:

        if not isinstance(returns.index, pd.DatetimeIndex):
            raise ValueError(
                "Returns must have a DatetimeIndex: forecast dates and "
                "Monte Carlo seeds are taken from it."
            )

        if not returns.index.is_unique:
            raise ValueError("Returns index has duplicate dates.")

        if not returns.index.is_monotonic_increasing:
            raise ValueError("Returns index must be sorted ascending.")

        missing = set(instrument_ids) - set(returns.columns)

        if missing:
            raise ValueError(
                "Missing historical returns for: "
                + ", ".join(sorted(missing))
            )

        frame = returns[instrument_ids].astype(float)

        usable_mask = np.isfinite(frame.to_numpy()).all(axis=1)
        usable = frame.loc[usable_mask]

        required = self.window + 1

        if len(usable) < required:
            raise ValueError(
                "Not enough usable return rows: need at least "
                f"{required} (a {self.window}-row window plus one "
                f"forecast date), got {len(usable)} usable of "
                f"{len(frame)} rows ({len(frame) - len(usable)} dropped "
                "for missing or non-finite returns)."
            )

        return usable, len(frame)

    def run(
        self,
        *,
        portfolio: Portfolio,
        returns: pd.DataFrame,
        method: str,
    ) -> RollingVaRRun:

        if method not in VAR_METHODS:
            raise ValueError(
                f"Unknown VaR method '{method}'. "
                f"Expected one of: {', '.join(VAR_METHODS)}."
            )

        position_values = _position_values(portfolio)

        if not position_values:
            raise ValueError("Portfolio has no positions.")

        instrument_ids = sorted(position_values)

        usable, total_rows = self._usable_returns(returns, instrument_ids)

        exposures = np.array(
            [position_values[instrument_id] for instrument_id in instrument_ids],
            dtype=float,
        )

        values = usable.to_numpy()
        dates = usable.index

        forecasts: dict[float, list[RollingForecast]] = {
            level: [] for level in self.confidence_levels
        }

        engine = {
            "historical": HistoricalVaREngine,
            "parametric": ParametricVaREngine,
            "monte_carlo": MonteCarloVaREngine,
        }[method](min_observations=self.window)

        for position in range(self.window, len(usable)):

            # Strictly before the forecast date: rows [t - window, t).
            window_returns = usable.iloc[position - self.window:position]

            forecast_date = dates[position]

            realized_pnl = float(values[position] @ exposures)

            seed = (
                per_date_seed(self.base_seed, forecast_date)
                if method == "monte_carlo"
                else None
            )

            for level in self.confidence_levels:

                if method == "monte_carlo":
                    result = engine.calculate(
                        portfolio=portfolio,
                        returns=window_returns,
                        confidence_level=level,
                        simulation_count=self.simulation_count,
                        random_seed=seed,
                    )
                else:
                    result = engine.calculate(
                        portfolio=portfolio,
                        returns=window_returns,
                        confidence_level=level,
                    )

                forecasts[level].append(
                    RollingForecast(
                        forecast_date=forecast_date.to_pydatetime(),
                        window_start=window_returns.index[0].to_pydatetime(),
                        window_end=window_returns.index[-1].to_pydatetime(),
                        observation_count=result.observation_count,
                        var=result.var,
                        expected_shortfall=result.expected_shortfall,
                        realized_pnl=realized_pnl,
                        random_seed=seed,
                    )
                )

        synthetic = is_synthetic(returns)
        source = returns.attrs.get(SOURCE_ATTR)

        results = [
            RollingVaRResult(
                method=method,
                portfolio_id=portfolio.portfolio_id,
                confidence_level=level,
                window=self.window,
                simulation_count=(
                    self.simulation_count if method == "monte_carlo" else None
                ),
                base_seed=(
                    self.base_seed if method == "monte_carlo" else None
                ),
                total_rows=total_rows,
                usable_rows=len(usable),
                dropped_rows=total_rows - len(usable),
                synthetic=synthetic,
                source=source,
                forecasts=forecasts[level],
            )
            for level in self.confidence_levels
        ]

        return RollingVaRRun(
            method=method,
            portfolio_id=portfolio.portfolio_id,
            window=self.window,
            results=results,
        )
