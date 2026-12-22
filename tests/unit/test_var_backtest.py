"""
Combined VaR backtester (exceptions + Kupiec + Christoffersen).

All P&L and VaR series here are SYNTHETIC, hand-built so the exception
pattern is known exactly.
"""

import pandas as pd
import pytest

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenIndependenceTest,
)
from model_validation_platform.validators.backtesting.kupiec import (
    KupiecPOFTest,
)
from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
)


VAR = 10_000.0


def _synthetic_series(length, exception_positions):
    """SYNTHETIC: flat VaR of 10,000; a loss of 15,000 on exception days,
    a gain of 1,000 otherwise."""

    index = pd.date_range("2025-01-02", periods=length, freq="B")

    pnl = pd.Series(1_000.0, index=index)
    pnl.iloc[list(exception_positions)] = -15_000.0

    var = pd.Series(VAR, index=index)

    return pnl, var


def _run(pnl, var, **kwargs):
    return VaRBacktester().run(
        model_name="SYNTHETIC_TEST_MODEL",
        realized_pnl=pnl,
        var_forecasts=var,
        confidence_level=0.99,
        **kwargs,
    )


def test_well_calibrated_model_passes_both_tests():
    pnl, var = _synthetic_series(250, [20, 80, 140, 200])

    result = _run(pnl, var)

    assert result.model_name == "SYNTHETIC_TEST_MODEL"
    assert result.exceptions.observation_count == 250
    assert result.exceptions.actual_exception_count == 4
    assert result.exceptions.expected_exception_count == pytest.approx(2.5)
    assert result.kupiec.passed is True
    assert result.christoffersen.passed is True
    assert result.overall_passed is True


def test_results_match_the_individual_tests():
    exceptions = [10, 11, 50, 120, 121, 200]
    pnl, var = _synthetic_series(250, exceptions)

    result = _run(pnl, var, significance_level=0.10)

    kupiec = KupiecPOFTest().run(
        observation_count=250,
        exception_count=6,
        confidence_level=0.99,
        significance_level=0.10,
    )
    christoffersen = ChristoffersenIndependenceTest().run(
        exceptions=result.exceptions.exceptions,
        significance_level=0.10,
    )

    assert result.kupiec == kupiec
    assert result.christoffersen == christoffersen
    assert [
        i for i, hit in enumerate(result.exceptions.exceptions) if hit
    ] == exceptions


def test_too_many_exceptions_fails_kupiec():
    pnl, var = _synthetic_series(250, range(0, 250, 25))  # 10 isolated

    result = _run(pnl, var)

    assert result.exceptions.actual_exception_count == 10
    assert result.kupiec.passed is False
    assert result.christoffersen.passed is True
    assert result.overall_passed is False


def test_clustered_exceptions_fail_christoffersen_only():
    # Right count for Kupiec (5 in 250) but all on consecutive days.
    pnl, var = _synthetic_series(250, [100, 101, 102, 103, 104])

    result = _run(pnl, var)

    assert result.kupiec.passed is True
    assert result.christoffersen.passed is False
    assert result.overall_passed is False


def test_loss_equal_to_var_is_not_an_exception():
    pnl, var = _synthetic_series(250, [])
    pnl.iloc[5] = -VAR

    result = _run(pnl, var)

    assert result.exceptions.actual_exception_count == 0


def test_series_are_aligned_on_dates():
    pnl, var = _synthetic_series(250, [20, 80])

    # VaR missing for the first 50 days: those days are dropped.
    result = _run(pnl, var.iloc[50:])

    assert result.exceptions.observation_count == 200
    assert result.exceptions.actual_exception_count == 1


def test_negative_var_is_rejected():
    pnl, var = _synthetic_series(250, [])
    var.iloc[0] = -1.0

    with pytest.raises(ValueError, match="non-negative"):
        _run(pnl, var)


def test_no_overlap_is_rejected():
    pnl, var = _synthetic_series(10, [])
    var.index = var.index + pd.Timedelta(days=365)

    with pytest.raises(ValueError, match="No aligned"):
        _run(pnl, var)


# ---------------------------------------------------------------------------
# Conditional-coverage warning (owner decision: overall_passed unchanged)
# ---------------------------------------------------------------------------

# SYNTHETIC pattern at 97.5%: 11 exceptions in 250 days, two back-to-back
# pairs. Kupiec LR 3.0301 (pass), independence LR 3.0998 (pass), but
# conditional coverage LR 6.1299, p = 0.0467 (fail at 5%).
BORDERLINE_EXCEPTIONS = [10, 11, 50, 51, 110, 130, 150, 170, 190, 210, 230]


def _run_borderline(significance_level=0.05):
    pnl, var = _synthetic_series(250, BORDERLINE_EXCEPTIONS)
    return VaRBacktester().run(
        model_name="SYNTHETIC_TEST_MODEL",
        realized_pnl=pnl,
        var_forecasts=var,
        confidence_level=0.975,
        significance_level=significance_level,
    )


def test_warning_when_only_conditional_coverage_fails():
    result = _run_borderline()

    assert result.kupiec.passed is True
    assert result.christoffersen.passed is True
    assert result.conditional_coverage.passed is False
    assert result.kupiec.likelihood_ratio == pytest.approx(3.0301, abs=5e-5)
    assert result.christoffersen.likelihood_ratio == pytest.approx(3.0998, abs=5e-5)
    assert result.conditional_coverage.p_value == pytest.approx(0.0467, abs=5e-5)

    assert result.overall_passed is True
    assert result.conditional_coverage_warning is True
    assert len(result.warnings) == 1
    assert "Conditional coverage fails" in result.warnings[0]


def test_warning_is_serialized_with_the_result():
    dumped = _run_borderline().model_dump()

    assert dumped["conditional_coverage_warning"] is True
    assert len(dumped["warnings"]) == 1


def test_no_warning_when_everything_passes():
    result = _run(*_synthetic_series(250, [20, 80, 140, 200]))

    assert result.conditional_coverage.passed is True
    assert result.conditional_coverage_warning is False
    assert result.warnings == []


def test_no_warning_when_a_component_test_already_fails():
    # Clustered: independence fails, so the failure is already visible.
    result = _run(*_synthetic_series(250, [100, 101, 102, 103, 104]))

    assert result.christoffersen.passed is False
    assert result.conditional_coverage.passed is False
    assert result.conditional_coverage_warning is False
    assert result.warnings == []


def test_no_warning_at_a_looser_significance_where_cc_passes():
    result = _run_borderline(significance_level=0.01)

    assert result.conditional_coverage.passed is True
    assert result.conditional_coverage_warning is False
