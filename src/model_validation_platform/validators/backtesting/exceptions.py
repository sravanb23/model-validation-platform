from pydantic import BaseModel, Field
import pandas as pd


class VaRExceptionResult(BaseModel):
    """
    Summary of realized VaR exceptions.
    """

    confidence_level: float = Field(
        gt=0,
        lt=1,
    )

    observation_count: int

    expected_exception_rate: float
    expected_exception_count: float

    actual_exception_count: int
    actual_exception_rate: float

    exceptions: list[bool]


class VaRExceptionAnalyzer:
    """
    Identify dates on which realized portfolio losses
    exceed the forecast VaR.

    Convention:

        VaR = positive loss number
        realized_pnl < 0 means loss

    An exception occurs when:

        -realized_pnl > VaR
    """

    @staticmethod
    def analyze(
        *,
        realized_pnl: pd.Series,
        var_forecasts: pd.Series,
        confidence_level: float,
    ) -> VaRExceptionResult:

        if not (
            0 < confidence_level < 1
        ):
            raise ValueError(
                "Confidence level must be "
                "between 0 and 1."
            )

        aligned = pd.concat(
            [
                realized_pnl.rename(
                    "realized_pnl"
                ),
                var_forecasts.rename(
                    "var"
                ),
            ],
            axis=1,
        ).dropna()

        if aligned.empty:
            raise ValueError(
                "No aligned VaR forecasts "
                "and realized P&L observations."
            )

        if (
            aligned["var"] < 0
        ).any():
            raise ValueError(
                "VaR forecasts must be "
                "non-negative loss amounts."
            )

        losses = (
            -aligned["realized_pnl"]
        )

        exception_series = (
            losses
            > aligned["var"]
        )

        observation_count = len(
            exception_series
        )

        actual_count = int(
            exception_series.sum()
        )

        expected_rate = (
            1.0 - confidence_level
        )

        return VaRExceptionResult(
            confidence_level=(
                confidence_level
            ),

            observation_count=(
                observation_count
            ),

            expected_exception_rate=(
                expected_rate
            ),

            expected_exception_count=(
                observation_count
                * expected_rate
            ),

            actual_exception_count=(
                actual_count
            ),

            actual_exception_rate=(
                actual_count
                / observation_count
            ),

            exceptions=[
                bool(value)
                for value
                in exception_series
            ],
        )