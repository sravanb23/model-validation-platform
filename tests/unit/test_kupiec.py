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