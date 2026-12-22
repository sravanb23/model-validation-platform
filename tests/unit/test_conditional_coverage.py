"""
Christoffersen conditional-coverage test (task 1.3).

Exception sequences here are SYNTHETIC and hand-built. Expected statistics
are computed in the test from the textbook formulas with ``math.log``,
independently of the Kupiec / Christoffersen classes.
"""

from math import exp, log

import pandas as pd
import pytest

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenIndependenceTest,
)
from model_validation_platform.validators.backtesting.conditional_coverage import (
    ConditionalCoverageTest,
)
from model_validation_platform.validators.backtesting.kupiec import (
    KupiecPOFTest,
)
from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
)


def _sequence(length, positions):
    sequence = [False] * length
    for position in positions:
        sequence[position] = True
    return sequence


def _components(length, positions, confidence_level=0.99, significance=0.05):
    kupiec = KupiecPOFTest().run(
        observation_count=length,
        exception_count=len(positions),
        confidence_level=confidence_level,
        significance_level=significance,
    )
    christoffersen = ChristoffersenIndependenceTest().run(
        exceptions=_sequence(length, positions),
        significance_level=significance,
    )
    return kupiec, christoffersen


def _xlogy(count, probability):
    return 0.0 if count == 0 else count * log(probability)


def _hand_lr_uc(length, exceptions, alpha):
    observed = exceptions / length
    restricted = _xlogy(length - exceptions, 1 - alpha) + _xlogy(exceptions, alpha)
    unrestricted = (
        _xlogy(length - exceptions, 1 - observed) + _xlogy(exceptions, observed)
    )
    return 2.0 * (unrestricted - restricted)


def _hand_lr_ind(n00, n01, n10, n11):
    pi01 = n01 / (n00 + n01)
    pi11 = n11 / (n10 + n11)
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)
    null = _xlogy(n00 + n10, 1 - pi) + _xlogy(n01 + n11, pi)
    alternative = (
        _xlogy(n00, 1 - pi01) + _xlogy(n01, pi01)
        + _xlogy(n10, 1 - pi11) + _xlogy(n11, pi11)
    )
    return 2.0 * (alternative - null)


def test_known_answer_with_clustered_exceptions():
    # Exceptions at 10, 11, 50, 120, 121, 200 in 250 days (99% VaR):
    # x = 6, transitions n00=239, n01=4, n10=4, n11=2.
    kupiec, christoffersen = _components(250, [10, 11, 50, 120, 121, 200])

    result = ConditionalCoverageTest().run(
        kupiec=kupiec, christoffersen=christoffersen
    )

    lr_uc = _hand_lr_uc(250, 6, 0.01)
    lr_ind = _hand_lr_ind(239, 4, 4, 2)
    lr_cc = lr_uc + lr_ind

    assert result.likelihood_ratio_uc == pytest.approx(lr_uc, abs=1e-10)
    assert result.likelihood_ratio_ind == pytest.approx(lr_ind, abs=1e-10)
    assert result.likelihood_ratio == pytest.approx(lr_cc, abs=1e-10)
    assert result.degrees_of_freedom == 2

    # chi-squared with 2 df: p = exp(-LR / 2).
    assert result.p_value == pytest.approx(exp(-lr_cc / 2), abs=1e-12)
    assert result.p_value == pytest.approx(0.0028917, abs=5e-7)
    assert result.passed is False


def test_no_exceptions_known_answer():
    # LR_uc = -2 * 250 * ln(0.99) and LR_ind = 0, so p = 0.99 ** 250:
    # Kupiec alone rejects (p = 0.025) but the 2-df joint test does not.
    kupiec, christoffersen = _components(250, [])

    result = ConditionalCoverageTest().run(
        kupiec=kupiec, christoffersen=christoffersen
    )

    assert result.likelihood_ratio == pytest.approx(-500 * log(0.99), abs=1e-10)
    assert result.p_value == pytest.approx(0.99 ** 250, abs=1e-12)
    assert kupiec.passed is False
    assert result.passed is True


def test_isolated_exceptions_at_the_expected_rate_pass():
    kupiec, christoffersen = _components(500, [40, 140, 240, 340, 440])

    result = ConditionalCoverageTest().run(
        kupiec=kupiec, christoffersen=christoffersen
    )

    assert result.likelihood_ratio_uc == pytest.approx(0.0, abs=1e-12)
    assert result.passed is True


def test_exception_on_the_first_day_is_counted_by_kupiec():
    # Day 0 starts no transition into an exception, but Kupiec counts it.
    kupiec, christoffersen = _components(250, [0, 100])

    result = ConditionalCoverageTest().run(
        kupiec=kupiec, christoffersen=christoffersen
    )

    assert result.likelihood_ratio == pytest.approx(
        _hand_lr_uc(250, 2, 0.01) + _hand_lr_ind(246, 1, 2, 0), abs=1e-10
    )


def test_significance_level_sets_the_verdict():
    kupiec, christoffersen = _components(250, [10, 11, 50, 120, 121, 200])

    strict = ConditionalCoverageTest().run(
        kupiec=kupiec, christoffersen=christoffersen, significance_level=0.001
    )

    assert strict.p_value > 0.001
    assert strict.passed is True
    assert strict.significance_level == 0.001


def test_results_from_different_series_are_rejected():
    kupiec, _ = _components(250, [10, 100])
    _, christoffersen = _components(100, [10, 50])

    with pytest.raises(ValueError, match="250 observations vs 99 transitions"):
        ConditionalCoverageTest().run(
            kupiec=kupiec, christoffersen=christoffersen
        )


def test_mismatched_exception_counts_are_rejected():
    _, christoffersen = _components(250, [10, 100])
    kupiec = KupiecPOFTest().run(
        observation_count=250, exception_count=7, confidence_level=0.99
    )

    with pytest.raises(ValueError, match="7 exceptions vs 2"):
        ConditionalCoverageTest().run(
            kupiec=kupiec, christoffersen=christoffersen
        )


@pytest.mark.parametrize("level", [0.0, 1.0])
def test_invalid_significance_level(level):
    kupiec, christoffersen = _components(250, [10])

    with pytest.raises(ValueError, match="Significance level"):
        ConditionalCoverageTest().run(
            kupiec=kupiec, christoffersen=christoffersen,
            significance_level=level,
        )


def test_backtester_reports_conditional_coverage():
    index = pd.date_range("2025-01-02", periods=250, freq="B")
    pnl = pd.Series(1_000.0, index=index)  # SYNTHETIC
    pnl.iloc[[10, 11, 50, 120, 121, 200]] = -15_000.0
    var = pd.Series(10_000.0, index=index)

    result = VaRBacktester().run(
        model_name="SYNTHETIC_TEST_MODEL",
        realized_pnl=pnl,
        var_forecasts=var,
        confidence_level=0.99,
        significance_level=0.10,
    )

    expected = ConditionalCoverageTest().run(
        kupiec=result.kupiec,
        christoffersen=result.christoffersen,
        significance_level=0.10,
    )

    assert result.conditional_coverage == expected
    assert result.conditional_coverage.passed is False
    # overall_passed is still Kupiec AND Christoffersen independence.
    assert result.overall_passed == (
        result.kupiec.passed and result.christoffersen.passed
    )
