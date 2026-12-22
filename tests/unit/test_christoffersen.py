import pytest
from scipy.special import xlogy
from scipy.stats import chi2

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenIndependenceTest,
)


def test_clustered_exceptions_are_detected():

    exceptions = (
        [False] * 100
        + [True] * 5
        + [False] * 100
        + [True] * 5
        + [False] * 100
    )

    result = (
        ChristoffersenIndependenceTest()
        .run(
            exceptions=exceptions,
            significance_level=0.05,
        )
    )

    assert result.n11 > 0

    assert (
        result.probability_11
        > result.probability_01
    )

    assert result.passed is False

# -------------------------------------------------------------------------
# Known-answer tests (ROADMAP task 0.3)
#
# Independent route: Bernoulli log-likelihoods written with
# scipy.special.xlogy (which defines 0 * log 0 = 0), sharing no code with
# ChristoffersenIndependenceTest.
# -------------------------------------------------------------------------


def _reference_lr_ind(n00, n01, n10, n11):
    def ll(hits, misses, p):
        return xlogy(hits, p) + xlogy(misses, 1.0 - p)

    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)

    return 2.0 * (
        ll(n01, n00, pi01) + ll(n11, n10, pi11) - ll(n01 + n11, n00 + n10, pi)
    )


def _sequence(length, exception_positions):
    sequence = [False] * length

    for position in exception_positions:
        sequence[position] = True

    return sequence


def test_christoffersen_known_answer_with_one_cluster():
    # Exceptions at 10, 11, 50, 120, 121, 200 in 250 days:
    # transitions n00=239, n01=4, n10=4, n11=2.
    result = ChristoffersenIndependenceTest().run(
        exceptions=_sequence(250, [10, 11, 50, 120, 121, 200]),
        significance_level=0.05,
    )

    assert (result.n00, result.n01, result.n10, result.n11) == (239, 4, 4, 2)
    assert result.probability_01 == pytest.approx(4 / 243, abs=1e-15)
    assert result.probability_11 == pytest.approx(2 / 6, abs=1e-15)
    assert result.unconditional_exception_probability == pytest.approx(
        6 / 249, abs=1e-15
    )

    assert result.likelihood_ratio == pytest.approx(8.13646857435807, abs=1e-10)
    assert result.likelihood_ratio == pytest.approx(
        _reference_lr_ind(239, 4, 4, 2), abs=1e-10
    )
    assert result.p_value == pytest.approx(
        chi2.sf(result.likelihood_ratio, df=1), abs=1e-12
    )
    assert result.passed is False


def test_christoffersen_isolated_exceptions_pass():
    result = ChristoffersenIndependenceTest().run(
        exceptions=_sequence(250, [20, 80, 140, 200]),
    )

    assert result.n11 == 0
    assert result.likelihood_ratio == pytest.approx(
        _reference_lr_ind(result.n00, result.n01, result.n10, 0), abs=1e-10
    )
    assert result.passed is True


def test_christoffersen_no_exceptions():
    result = ChristoffersenIndependenceTest().run(exceptions=[False] * 250)

    assert (result.n00, result.n01, result.n10, result.n11) == (249, 0, 0, 0)
    assert result.likelihood_ratio == 0.0
    assert result.p_value == pytest.approx(1.0)
    assert result.passed is True


def test_christoffersen_all_exceptions():
    result = ChristoffersenIndependenceTest().run(exceptions=[True] * 50)

    assert (result.n00, result.n01, result.n10, result.n11) == (0, 0, 0, 49)
    assert result.likelihood_ratio == 0.0
    assert result.passed is True


def test_christoffersen_exception_on_last_day_only():
    # No transition out of state 1: probability_11 defined as 0.
    result = ChristoffersenIndependenceTest().run(
        exceptions=_sequence(100, [99]),
    )

    assert (result.n00, result.n01, result.n10, result.n11) == (98, 1, 0, 0)
    assert result.probability_11 == 0.0
    assert result.likelihood_ratio == pytest.approx(
        _reference_lr_ind(98, 1, 0, 0), abs=1e-10
    )


def test_christoffersen_requires_two_observations():
    with pytest.raises(ValueError, match="two observations"):
        ChristoffersenIndependenceTest().run(exceptions=[True])
