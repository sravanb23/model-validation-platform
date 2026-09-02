import pandas as pd

from model_validation_platform.validators.backtesting.exceptions import (
    VaRExceptionAnalyzer,
)


def test_var_exception_detection():

    realized_pnl = pd.Series(
        [
            100.0,
            -50.0,
            -120.0,
            -90.0,
            -200.0,
        ]
    )

    var_forecasts = pd.Series(
        [
            100.0,
            100.0,
            100.0,
            100.0,
            150.0,
        ]
    )

    result = (
        VaRExceptionAnalyzer.analyze(
            realized_pnl=(
                realized_pnl
            ),
            var_forecasts=(
                var_forecasts
            ),
            confidence_level=0.99,
        )
    )

    assert (
        result.actual_exception_count
        == 2
    )

    assert result.exceptions == [
        False,
        False,
        True,
        False,
        True,
    ]