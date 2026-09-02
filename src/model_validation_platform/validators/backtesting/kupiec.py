from math import log

from pydantic import BaseModel, Field
from scipy.stats import chi2


class KupiecTestResult(BaseModel):
    """
    Kupiec unconditional-coverage / POF test.
    """

    observation_count: int
    exception_count: int

    expected_exception_probability: float
    observed_exception_probability: float

    likelihood_ratio: float
    p_value: float

    significance_level: float = Field(
        gt=0,
        lt=1,
    )

    passed: bool


class KupiecPOFTest:
    """
    Tests whether the observed exception frequency
    is statistically consistent with the VaR
    confidence level.
    """

    @staticmethod
    def _log_probability_term(
        *,
        count: int,
        probability: float,
    ) -> float:

        if count == 0:
            return 0.0

        if probability <= 0:
            return float("-inf")

        return (
            count
            * log(probability)
        )

    def run(
        self,
        *,
        observation_count: int,
        exception_count: int,
        confidence_level: float,
        significance_level: float = 0.05,
    ) -> KupiecTestResult:

        if observation_count <= 0:
            raise ValueError(
                "Observation count must "
                "be positive."
            )

        if not (
            0 <= exception_count
            <= observation_count
        ):
            raise ValueError(
                "Exception count must be "
                "between 0 and observation count."
            )

        if not (
            0 < confidence_level < 1
        ):
            raise ValueError(
                "Confidence level must "
                "be between 0 and 1."
            )

        expected_probability = (
            1.0 - confidence_level
        )

        observed_probability = (
            exception_count
            / observation_count
        )

        non_exception_count = (
            observation_count
            - exception_count
        )

        # Restricted likelihood:
        # exception probability fixed at
        # the model's expected alpha.

        restricted_ll = (
            self._log_probability_term(
                count=exception_count,
                probability=(
                    expected_probability
                ),
            )
            +
            self._log_probability_term(
                count=non_exception_count,
                probability=(
                    1.0
                    - expected_probability
                ),
            )
        )

        # Unrestricted likelihood:
        # exception probability estimated
        # from the observations.

        unrestricted_ll = (
            self._log_probability_term(
                count=exception_count,
                probability=(
                    observed_probability
                ),
            )
            +
            self._log_probability_term(
                count=non_exception_count,
                probability=(
                    1.0
                    - observed_probability
                ),
            )
        )

        likelihood_ratio = max(
            0.0,
            2.0
            * (
                unrestricted_ll
                - restricted_ll
            ),
        )

        p_value = float(
            chi2.sf(
                likelihood_ratio,
                df=1,
            )
        )

        return KupiecTestResult(
            observation_count=(
                observation_count
            ),
            exception_count=(
                exception_count
            ),

            expected_exception_probability=(
                expected_probability
            ),

            observed_exception_probability=(
                observed_probability
            ),

            likelihood_ratio=(
                likelihood_ratio
            ),

            p_value=p_value,

            significance_level=(
                significance_level
            ),

            passed=(
                p_value
                >= significance_level
            ),
        )