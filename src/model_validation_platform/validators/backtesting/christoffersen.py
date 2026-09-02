from math import log

from pydantic import BaseModel, Field
from scipy.stats import chi2


class ChristoffersenTestResult(BaseModel):
    """
    Christoffersen exception-independence test.
    """

    n00: int
    n01: int
    n10: int
    n11: int

    probability_01: float
    probability_11: float

    unconditional_exception_probability: float

    likelihood_ratio: float
    p_value: float

    significance_level: float = Field(
        gt=0,
        lt=1,
    )

    passed: bool


class ChristoffersenIndependenceTest:
    """
    Tests whether VaR exceptions occur independently
    through time.

    Transition notation:

        0 -> 0 : n00
        0 -> 1 : n01
        1 -> 0 : n10
        1 -> 1 : n11
    """

    @staticmethod
    def _term(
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
        exceptions: list[bool],
        significance_level: float = 0.05,
    ) -> ChristoffersenTestResult:

        if len(exceptions) < 2:
            raise ValueError(
                "At least two observations "
                "are required."
            )

        n00 = 0
        n01 = 0
        n10 = 0
        n11 = 0

        for previous, current in zip(
            exceptions[:-1],
            exceptions[1:],
        ):

            if not previous and not current:
                n00 += 1

            elif (
                not previous
                and current
            ):
                n01 += 1

            elif (
                previous
                and not current
            ):
                n10 += 1

            else:
                n11 += 1

        row_zero_total = (
            n00 + n01
        )

        row_one_total = (
            n10 + n11
        )

        probability_01 = (
            n01 / row_zero_total
            if row_zero_total > 0
            else 0.0
        )

        probability_11 = (
            n11 / row_one_total
            if row_one_total > 0
            else 0.0
        )

        transition_count = (
            n00
            + n01
            + n10
            + n11
        )

        unconditional_probability = (
            (n01 + n11)
            / transition_count
        )

        # -------------------------------------------------
        # Null hypothesis:
        #
        # exception probability is independent of
        # the previous day's state.
        # -------------------------------------------------

        null_ll = (
            self._term(
                n01 + n11,
                unconditional_probability,
            )
            +
            self._term(
                n00 + n10,
                1.0
                - unconditional_probability,
            )
        )

        # -------------------------------------------------
        # Alternative:
        #
        # probability depends on whether yesterday
        # was an exception.
        # -------------------------------------------------

        alternative_ll = (
            self._term(
                n01,
                probability_01,
            )
            +
            self._term(
                n00,
                1.0
                - probability_01,
            )
            +
            self._term(
                n11,
                probability_11,
            )
            +
            self._term(
                n10,
                1.0
                - probability_11,
            )
        )

        likelihood_ratio = max(
            0.0,
            2.0
            * (
                alternative_ll
                - null_ll
            ),
        )

        p_value = float(
            chi2.sf(
                likelihood_ratio,
                df=1,
            )
        )

        return ChristoffersenTestResult(
            n00=n00,
            n01=n01,
            n10=n10,
            n11=n11,

            probability_01=(
                probability_01
            ),

            probability_11=(
                probability_11
            ),

            unconditional_exception_probability=(
                unconditional_probability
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