"""
Christoffersen conditional-coverage test (task 1.3).

Joint test of correct exception frequency *and* independence:

    LR_cc = LR_uc + LR_ind  ~  chi-squared(2) under the null

- LR_uc is the Kupiec POF statistic on all T observations.
- LR_ind is the Christoffersen independence statistic on the T - 1
  day-to-day transitions.

This is the standard decomposition (Christoffersen, 1998). Strictly, the
identity is exact when LR_uc is computed on the same T - 1 transitions, so
the sum here differs from the "direct" statistic only by the first
observation's contribution. The convention was fixed before any result was
seen and is not tuned.

With two degrees of freedom the p-value has the closed form
p = exp(-LR_cc / 2).
"""

from pydantic import BaseModel, Field
from scipy.stats import chi2

from model_validation_platform.validators.backtesting.christoffersen import (
    ChristoffersenTestResult,
)
from model_validation_platform.validators.backtesting.kupiec import (
    KupiecTestResult,
)


DEGREES_OF_FREEDOM = 2


class ConditionalCoverageResult(BaseModel):
    """Christoffersen conditional-coverage test result."""

    likelihood_ratio_uc: float
    likelihood_ratio_ind: float

    likelihood_ratio: float
    degrees_of_freedom: int = DEGREES_OF_FREEDOM
    p_value: float

    significance_level: float = Field(gt=0, lt=1)

    passed: bool


class ConditionalCoverageTest:
    """Combine a Kupiec and a Christoffersen result from the same series."""

    def run(
        self,
        *,
        kupiec: KupiecTestResult,
        christoffersen: ChristoffersenTestResult,
        significance_level: float = 0.05,
    ) -> ConditionalCoverageResult:

        if not 0 < significance_level < 1:
            raise ValueError(
                "Significance level must be between 0 and 1."
            )

        transitions = (
            christoffersen.n00
            + christoffersen.n01
            + christoffersen.n10
            + christoffersen.n11
        )

        if kupiec.observation_count != transitions + 1:
            raise ValueError(
                "Kupiec and Christoffersen results are not from the same "
                f"series: {kupiec.observation_count} observations vs "
                f"{transitions} transitions (expected observations - 1)."
            )

        exceptions_after_first = christoffersen.n01 + christoffersen.n11

        if not (
            exceptions_after_first
            <= kupiec.exception_count
            <= exceptions_after_first + 1
        ):
            raise ValueError(
                "Kupiec and Christoffersen results are not from the same "
                f"series: {kupiec.exception_count} exceptions vs "
                f"{exceptions_after_first} after the first day."
            )

        likelihood_ratio = (
            kupiec.likelihood_ratio + christoffersen.likelihood_ratio
        )

        p_value = float(chi2.sf(likelihood_ratio, df=DEGREES_OF_FREEDOM))

        return ConditionalCoverageResult(
            likelihood_ratio_uc=kupiec.likelihood_ratio,
            likelihood_ratio_ind=christoffersen.likelihood_ratio,
            likelihood_ratio=likelihood_ratio,
            p_value=p_value,
            significance_level=significance_level,
            passed=p_value >= significance_level,
        )
