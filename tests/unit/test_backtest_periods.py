"""
Sub-period backtests (task 1.6). Series are SYNTHETIC and hand-built.
"""

import pandas as pd
import pytest

from model_validation_platform.validators.backtesting.periods import (
    backtest_by_period,
)


def _series():
    """SYNTHETIC: 100 business days from 2008-01-01, flat VaR 10,000,
    losses of 15,000 on four known days."""

    index = pd.bdate_range("2008-01-01", periods=100)
    pnl = pd.Series(500.0, index=index)
    var = pd.Series(10_000.0, index=index)
    hits = ["2008-01-15", "2008-02-20", "2008-03-04", "2008-05-01"]
    pnl.loc[pd.to_datetime(hits)] = -15_000.0
    return pnl, var


def _run(periods, **kwargs):
    pnl, var = _series()
    return backtest_by_period(
        model_name="SYNTHETIC",
        realized_pnl=pnl,
        var_forecasts=var,
        confidence_level=0.99,
        periods=periods,
        **kwargs,
    )


def test_periods_slice_inclusive_date_ranges():
    results = _run(
        {
            "full": (None, None),
            "february": ("2008-02-01", "2008-02-29"),
            "march_4_only": ("2008-03-04", "2008-03-04"),
            "from_march": ("2008-03-01", None),
        }
    )

    full = results["full"]
    feb = results["february"]
    tail = results["from_march"]

    assert full.exceptions.observation_count == 100
    assert full.exceptions.actual_exception_count == 4

    assert feb.exceptions.observation_count == 21
    assert feb.exceptions.actual_exception_count == 1

    # One day is not enough for the independence test.
    assert results["march_4_only"] is None

    # 2008-03-03 .. 2008-05-19 (last of the 100 business days): 21 + 22 + 13.
    assert tail.exceptions.observation_count == 56
    assert tail.exceptions.actual_exception_count == 2
    assert tail.model_name == "SYNTHETIC [from_march]"


def test_period_outside_the_data_gives_none():
    assert _run({"2020": ("2020-02-19", "2020-04-30")})["2020"] is None


def test_significance_level_is_passed_through():
    result = _run({"full": (None, None)}, significance_level=0.10)["full"]

    assert result.kupiec.significance_level == 0.10
    assert result.conditional_coverage.significance_level == 0.10


def test_invalid_periods():
    with pytest.raises(ValueError, match="At least one period"):
        _run({})

    with pytest.raises(ValueError, match="starts after it ends"):
        _run({"bad": ("2008-03-01", "2008-02-01")})
