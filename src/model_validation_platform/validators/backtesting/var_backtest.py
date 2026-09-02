import pandas as pd
from pydantic import BaseModel, Field

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenIndependenceTest,
    ChristoffersenTestResult,
)
from model_validation_platform.validators.backtesting.exceptions import (
    VaRExceptionAnalyzer,
    VaRExceptionResult,
)
from model_validation_platform.validators.backtesting.kupiec import (
    KupiecPOFTest,
    KupiecTestResult,
)


class VaRBacktestResult(BaseModel):
    """
    Complete statistical VaR backtest.
    """

    model_name: str

    confidence_level: float = Field(
        gt=0,
        lt=1,
    )

    exceptions: VaRExceptionResult

    kupiec: KupiecTestResult

    christoffersen: (
        ChristoffersenTestResult
    )

    @property
    def overall_passed(self) -> bool:
        return (
            self.kupiec.passed
            and self.christoffersen.passed
        )


class VaRBacktester:
    """
    Statistical validation framework for
    one-day VaR forecasts.
    """

    def run(
        self,
        *,
        model_name: str,
        realized_pnl: pd.Series,
        var_forecasts: pd.Series,
        confidence_level: float,
        significance_level: float = 0.05,
    ) -> VaRBacktestResult:

        exception_result = (
            VaRExceptionAnalyzer.analyze(
                realized_pnl=realized_pnl,
                var_forecasts=var_forecasts,
                confidence_level=(
                    confidence_level
                ),
            )
        )

        kupiec_result = (
            KupiecPOFTest().run(
                observation_count=(
                    exception_result
                    .observation_count
                ),
                exception_count=(
                    exception_result
                    .actual_exception_count
                ),
                confidence_level=(
                    confidence_level
                ),
                significance_level=(
                    significance_level
                ),
            )
        )

        christoffersen_result = (
            ChristoffersenIndependenceTest()
            .run(
                exceptions=(
                    exception_result
                    .exceptions
                ),
                significance_level=(
                    significance_level
                ),
            )
        )

        return VaRBacktestResult(
            model_name=model_name,

            confidence_level=(
                confidence_level
            ),

            exceptions=(
                exception_result
            ),

            kupiec=(
                kupiec_result
            ),

            christoffersen=(
                christoffersen_result
            ),
        )