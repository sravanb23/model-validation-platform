import math
import pytest
from scipy.stats import binom, chi2

from model_validation_platform.validators.backtesting.kupiec import (
    KupiecPOFTest,
)


def test_reasonable_exception_count_passes():

    result = KupiecPOFTest().run(
        observation_count=500,
        exception_count=5,
        confidence_level=0.99,
        significance_level=0.05,
    )

    assert result.passed is True

    assert (
        result.observed_exception_probability
        == 0.01
    )


def test_excessive_exceptions_fail():

    result = KupiecPOFTest().run(
        observation_count=500,
        exception_count=20,
        confidence_level=0.99,
        significance_level=0.05,
    )

    assert result.passed is False

# -------------------------------------------------------------------------
# Known-answer tests (ROADMAP task 0.3)
#
# Independent route: the Kupiec LR is the binomial log-likelihood ratio
#     LR = 2 [ log Bin(x; T, x/T) - log Bin(x; T, p) ]
# (the binomial coefficient cancels). scipy's binom.logpmf computes it
# without sharing any code with KupiecPOFTest.
# -------------------------------------------------------------------------


def _reference_lr(exceptions: int, observations: int, p: float) -> float:
    return 2.0 * (
        binom.logpmf(exceptions, observations, exceptions / observations)
        - binom.logpmf(exceptions, observations, p)
    )


@pytest.mark.parametrize(
    "exceptions, expected_lr, expected_passed",
    [
        # Literal values (T=250, 99% VaR) cross-checked against the
        # binomial route below.
        (0, 5.025167926750726, False),
        (1, 1.1764911353210774, True),
        (2, 0.10843521623679919, True),
        (5, 1.956809788230622, True),
        (6, 3.5553547710617437, True),
        (7, 5.496990447792683, False),
        (10, 12.955491062356018, False),
    ],
)
def test_kupiec_lr_known_answers(exceptions, expected_lr, expected_passed):
    result = KupiecPOFTest().run(
        observation_count=250,
        exception_count=exceptions,
        confidence_level=0.99,
        significance_level=0.05,
    )

    assert result.likelihood_ratio == pytest.approx(expected_lr, abs=1e-10)
    assert result.likelihood_ratio == pytest.approx(
        _reference_lr(exceptions, 250, 0.01), abs=1e-10
    )
    assert result.p_value == pytest.approx(
        chi2.sf(expected_lr, df=1), abs=1e-10
    )
    assert result.passed is expected_passed


def test_kupiec_zero_exceptions_is_closed_form():
    # x = 0: LR = -2 T ln(1 - p).

    result = KupiecPOFTest().run(
        observation_count=250,
        exception_count=0,
        confidence_level=0.99,
    )

    assert result.likelihood_ratio == pytest.approx(
        -2.0 * 250 * math.log(0.99), abs=1e-10
    )


def test_kupiec_all_exceptions_is_closed_form():
    # x = T: LR = -2 T ln(p).

    result = KupiecPOFTest().run(
        observation_count=100,
        exception_count=100,
        confidence_level=0.99,
    )

    assert result.likelihood_ratio == pytest.approx(
        -2.0 * 100 * math.log(0.01), abs=1e-10
    )
    assert result.passed is False


@pytest.mark.parametrize(
    "kwargs, message",
    [
        (dict(observation_count=0, exception_count=0, confidence_level=0.99), "Observation count"),
        (dict(observation_count=10, exception_count=11, confidence_level=0.99), "Exception count"),
        (dict(observation_count=10, exception_count=-1, confidence_level=0.99), "Exception count"),
        (dict(observation_count=10, exception_count=1, confidence_level=1.0), "Confidence level"),
    ],
)
def test_kupiec_rejects_invalid_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        KupiecPOFTest().run(**kwargs)
