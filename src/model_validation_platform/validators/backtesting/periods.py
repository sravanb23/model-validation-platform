"""
Backtest a forecast series over named sub-periods (task 1.6).

Each period is an inclusive (start, end) date range; ``None`` means open.
The full series and each period are judged with the same ``VaRBacktester``
(exceptions, Kupiec, Christoffersen, conditional coverage).

Short periods have little power: about 80 trading days at 99% expect fewer
than one exception, so a "pass" there is weak evidence. Report the
observation count next to every result.
"""

import pandas as pd

from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
    VaRBacktestResult,
)


MIN_OBSERVATIONS = 2


def backtest_by_period(
    *,
    model_name: str,
    realized_pnl: pd.Series,
    var_forecasts: pd.Series,
    confidence_level: float,
    periods: dict[str, tuple[str | None, str | None]],
    significance_level: float = 0.05,
) -> dict[str, VaRBacktestResult | None]:
    """
    Run the backtester on each period. A period with fewer than two
    forecasts gives ``None`` (no test is possible).
    """

    if not periods:
        raise ValueError("At least one period is required.")

    results: dict[str, VaRBacktestResult | None] = {}

    for name, (start, end) in periods.items():
        if start is not None and end is not None and (
            pd.Timestamp(start) > pd.Timestamp(end)
        ):
            raise ValueError(f"Period '{name}' starts after it ends.")

        pnl = realized_pnl.loc[start:end]
        var = var_forecasts.loc[start:end]

        if len(pnl.index.intersection(var.index)) < MIN_OBSERVATIONS:
            results[name] = None
            continue

        results[name] = VaRBacktester().run(
            model_name=f"{model_name} [{name}]",
            realized_pnl=pnl,
            var_forecasts=var,
            confidence_level=confidence_level,
            significance_level=significance_level,
        )

    return results
