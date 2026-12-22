import pandas as pd
from pydantic import BaseModel, Field, computed_field

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenIndependenceTest,
    ChristoffersenTestResult,
)
from model_validation_platform.validators.backtesting.conditional_coverage import (
    ConditionalCoverageResult,
    ConditionalCoverageTest,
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

    conditional_coverage: (
        ConditionalCoverageResult
    )

    @property
    def overall_passed(self) -> bool:
        # Unchanged by task 1.3: Kupiec and Christoffersen independence.
        # Conditional coverage is reported alongside with its own result.
        return (
            self.kupiec.passed
            and self.christoffersen.passed
        )

    @computed_field
    @property
    def conditional_coverage_warning(self) -> bool:
        """
        True when both component tests pass but the joint conditional-
        coverage test fails. ``overall_passed`` stays True in that case
        (owner decision); this flag makes the disagreement visible.
        """

        return (
            self.kupiec.passed
            and self.christoffersen.passed
            and not self.conditional_coverage.passed
        )

    @computed_field
    @property
    def warnings(self) -> list[str]:
        if not self.conditional_coverage_warning:
            return []

        return [
            "Conditional coverage fails "
            f"(LR_cc {self.conditional_coverage.likelihood_ratio:.6f}, "
            f"p {self.conditional_coverage.p_value:.4f} < "
            f"{self.conditional_coverage.significance_level}) although "
            "Kupiec and Christoffersen independence both pass: frequency "
            "and clustering are each borderline. overall_passed is not "
            "changed by this warning."
        ]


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

        conditional_coverage_result = (
            ConditionalCoverageTest().run(
                kupiec=kupiec_result,
                christoffersen=(
                    christoffersen_result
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

            conditional_coverage=(
                conditional_coverage_result
            ),
        )