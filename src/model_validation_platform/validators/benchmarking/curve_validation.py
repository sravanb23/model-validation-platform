from pydantic import BaseModel, Field

from model_validation_platform.analytics_engine.curves.bootstrap import (
    BootstrapResult,
)
from model_validation_platform.validators.benchmarking.quantlib_curve import (
    QuantLibCurveResult,
)


class CurveNodeValidation(BaseModel):
    maturity_years: float

    primary_discount_factor: float
    challenger_discount_factor: float

    discount_factor_difference: float
    discount_factor_tolerance: float

    discount_factor_passed: bool

    primary_zero_rate: float
    challenger_zero_rate: float

    zero_rate_difference_bps: float
    zero_rate_tolerance_bps: float

    zero_rate_passed: bool

    challenger_repricing_error: float
    repricing_tolerance: float

    repricing_passed: bool

    @property
    def passed(self) -> bool:
        return (
            self.discount_factor_passed
            and self.zero_rate_passed
            and self.repricing_passed
        )


class CurveBootstrapValidationResult(
    BaseModel
):
    source_curve_id: str

    nodes: list[
        CurveNodeValidation
    ] = Field(
        default_factory=list
    )

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def failed_count(self) -> int:
        return sum(
            not node.passed
            for node in self.nodes
        )

    @property
    def passed_count(self) -> int:
        return (
            self.node_count
            - self.failed_count
        )

    @property
    def overall_passed(self) -> bool:
        return (
            self.node_count > 0
            and self.failed_count == 0
        )

    @property
    def max_discount_factor_difference(
        self,
    ) -> float:

        if not self.nodes:
            return 0.0

        return max(
            node.discount_factor_difference
            for node in self.nodes
        )

    @property
    def max_zero_rate_difference_bps(
        self,
    ) -> float:

        if not self.nodes:
            return 0.0

        return max(
            node.zero_rate_difference_bps
            for node in self.nodes
        )

    @property
    def max_repricing_error(
        self,
    ) -> float:

        if not self.nodes:
            return 0.0

        return max(
            node.challenger_repricing_error
            for node in self.nodes
        )


class CurveBootstrapValidator:
    """
    Compare our Treasury bootstrap against
    QuantLib's independent helper-based bootstrap.
    """

    def validate(
        self,
        *,
        primary: BootstrapResult,
        challenger: QuantLibCurveResult,
        discount_factor_tolerance: float = 1e-8,
        zero_rate_tolerance_bps: float = 1e-4,
        repricing_tolerance: float = 1e-6,
    ) -> CurveBootstrapValidationResult:

        if (
            primary.source_curve_id
            != challenger.source_curve_id
        ):
            raise ValueError(
                "Primary and challenger "
                "use different source curves."
            )

        if (
            primary.curve_date
            != challenger.curve_date
        ):
            raise ValueError(
                "Primary and challenger "
                "use different curve dates."
            )

        # Every primary node, bills included: the
        # challenger fits the 1M-4M quotes too.
        primary_lookup = {
            round(
                point.maturity_years,
                10,
            ): point
            for point in primary.points
        }

        nodes = []

        for challenger_point in (
            challenger.points
        ):

            maturity_key = round(
                challenger_point.maturity_years,
                10,
            )

            primary_point = (
                primary_lookup.get(
                    maturity_key
                )
            )

            if primary_point is None:
                raise ValueError(
                    "Primary bootstrap has "
                    "no matching point at "
                    f"{challenger_point.maturity_years}Y."
                )

            # Both models must place the node on the
            # same calendar date, or their zero rates
            # are not comparable.
            if (
                primary_point.maturity_date
                != challenger_point.maturity_date
            ):
                raise ValueError(
                    "Node date mismatch at "
                    f"{challenger_point.maturity_years}Y: "
                    f"primary {primary_point.maturity_date}, "
                    f"challenger {challenger_point.maturity_date}."
                )

            discount_factor_difference = abs(
                primary_point.discount_factor
                - challenger_point.discount_factor
            )

            zero_rate_difference_bps = (
                abs(
                    primary_point.zero_rate_decimal
                    - challenger_point.zero_rate_decimal
                )
                * 10_000.0
            )

            nodes.append(
                CurveNodeValidation(
                    maturity_years=(
                        challenger_point
                        .maturity_years
                    ),

                    primary_discount_factor=(
                        primary_point
                        .discount_factor
                    ),

                    challenger_discount_factor=(
                        challenger_point
                        .discount_factor
                    ),

                    discount_factor_difference=(
                        discount_factor_difference
                    ),

                    discount_factor_tolerance=(
                        discount_factor_tolerance
                    ),

                    discount_factor_passed=(
                        discount_factor_difference
                        <= discount_factor_tolerance
                    ),

                    primary_zero_rate=(
                        primary_point
                        .zero_rate_decimal
                    ),

                    challenger_zero_rate=(
                        challenger_point
                        .zero_rate_decimal
                    ),

                    zero_rate_difference_bps=(
                        zero_rate_difference_bps
                    ),

                    zero_rate_tolerance_bps=(
                        zero_rate_tolerance_bps
                    ),

                    zero_rate_passed=(
                        zero_rate_difference_bps
                        <= zero_rate_tolerance_bps
                    ),

                    challenger_repricing_error=(
                        challenger_point
                        .quote_repricing_error
                    ),

                    repricing_tolerance=(
                        repricing_tolerance
                    ),

                    repricing_passed=(
                        challenger_point
                        .quote_repricing_error
                        <= repricing_tolerance
                    ),
                )
            )

        return (
            CurveBootstrapValidationResult(
                source_curve_id=(
                    primary.source_curve_id
                ),
                nodes=nodes,
            )
        )