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