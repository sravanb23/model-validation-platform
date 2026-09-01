from pydantic import BaseModel, Field

from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsResult,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)
from model_validation_platform.validators.benchmarking.quantlib_bond import (
    QuantLibBondResult,
)


class MetricComparison(BaseModel):
    metric_name: str

    primary_value: float
    challenger_value: float

    absolute_difference: float
    relative_difference: float | None

    tolerance: float = Field(
        ge=0
    )

    passed: bool


class CashFlowComparison(BaseModel):
    primary_count: int
    challenger_count: int

    dates_match: bool

    max_amount_difference: float

    tolerance: float = Field(
        ge=0
    )

    passed: bool


class BondBenchmarkResult(BaseModel):
    instrument_id: str

    price_comparison: MetricComparison

    yield_comparison: MetricComparison

    macaulay_duration_comparison: (
        MetricComparison
    )

    modified_duration_comparison: (
        MetricComparison
    )

    convexity_comparison: MetricComparison

    dv01_comparison: MetricComparison

    cash_flow_comparison: (
        CashFlowComparison
    )

    @property
    def overall_passed(self) -> bool:

        return all(
            (
                self.price_comparison.passed,
                self.yield_comparison.passed,
                self.macaulay_duration_comparison.passed,
                self.modified_duration_comparison.passed,
                self.convexity_comparison.passed,
                self.dv01_comparison.passed,
                self.cash_flow_comparison.passed,
            )
        )


class BondBenchmarkValidator:
    """
    Compare our fixed-rate bond implementation
    against an independent challenger.
    """

    @staticmethod
    def _compare_metric(
        *,
        metric_name: str,
        primary_value: float,
        challenger_value: float,
        tolerance: float,
    ) -> MetricComparison:

        difference = abs(
            primary_value
            - challenger_value
        )

        relative_difference = None

        if challenger_value != 0:
            relative_difference = (
                difference
                / abs(challenger_value)
            )

        return MetricComparison(
            metric_name=metric_name,
            primary_value=primary_value,
            challenger_value=challenger_value,
            absolute_difference=difference,
            relative_difference=(
                relative_difference
            ),
            tolerance=tolerance,
            passed=(
                difference
                <= tolerance
            ),
        )

    @staticmethod
    def _compare_cash_flows(
        *,
        bond: FixedRateBond,
        challenger: QuantLibBondResult,
        price_tolerance: float,
    ) -> CashFlowComparison:

        primary_flows = bond.cash_flows(
            challenger.valuation_date
        )

        primary_lookup = {
            flow.payment_date:
                flow.total_amount
            for flow in primary_flows
        }

        challenger_lookup = {
            flow.payment_date:
                flow.total_amount
            for flow in challenger.cash_flows
        }

        dates_match = (
            set(primary_lookup)
            == set(challenger_lookup)
        )

        common_dates = (
            set(primary_lookup)
            & set(challenger_lookup)
        )

        amount_differences = [
            abs(
                primary_lookup[payment_date]
                - challenger_lookup[
                    payment_date
                ]
            )
            for payment_date
            in common_dates
        ]

        max_amount_difference = (
            max(amount_differences)
            if amount_differences
            else 0.0
        )

        passed = (
            dates_match
            and (
                max_amount_difference
                <= price_tolerance
            )
        )

        return CashFlowComparison(
            primary_count=(
                len(primary_flows)
            ),
            challenger_count=(
                len(challenger.cash_flows)
            ),
            dates_match=dates_match,
            max_amount_difference=(
                max_amount_difference
            ),
            tolerance=price_tolerance,
            passed=passed,
        )

    def validate(
        self,
        *,
        bond: FixedRateBond,
        primary: BondAnalyticsResult,
        challenger: QuantLibBondResult,

        price_tolerance: float = 0.01,

        yield_tolerance: float = 1e-8,

        macaulay_duration_tolerance: float = 1e-6,

        modified_duration_tolerance: float = 1e-6,

        convexity_tolerance: float = 1e-5,

        dv01_tolerance: float = 0.01,

        cash_flow_tolerance: float = 0.01,

    ) -> BondBenchmarkResult:

        if (
            primary.instrument_id
            != challenger.instrument_id
        ):
            raise ValueError(
                "Primary and challenger results "
                "refer to different instruments."
            )

        if (
            primary.valuation_date
            != challenger.valuation_date
        ):
            raise ValueError(
                "Primary and challenger results "
                "use different valuation dates."
            )

        price_comparison = (
            self._compare_metric(
                metric_name="Dirty Price",
                primary_value=(
                    primary.dirty_price
                ),
                challenger_value=(
                    challenger.dirty_price
                ),
                tolerance=price_tolerance,
            )
        )

        yield_comparison = (
            self._compare_metric(
                metric_name="Yield to Maturity",
                primary_value=(
                    primary.yield_to_maturity
                ),
                challenger_value=(
                    challenger.yield_to_maturity
                ),
                tolerance=yield_tolerance,
            )
        )

        macaulay_duration_comparison = (
            self._compare_metric(
                metric_name="Macaulay Duration",
                primary_value=(
                    primary.macaulay_duration
                ),
                challenger_value=(
                    challenger.macaulay_duration
                ),
                tolerance=(
                    macaulay_duration_tolerance
                ),
            )
        )

        modified_duration_comparison = (
            self._compare_metric(
                metric_name="Modified Duration",
                primary_value=(
                    primary.modified_duration
                ),
                challenger_value=(
                    challenger.modified_duration
                ),
                tolerance=(
                    modified_duration_tolerance
                ),
            )
        )

        convexity_comparison = (
            self._compare_metric(
                metric_name="Convexity",
                primary_value=(
                    primary.convexity
                ),
                challenger_value=(
                    challenger.convexity
                ),
                tolerance=convexity_tolerance,
            )
        )

        dv01_comparison = (
            self._compare_metric(
                metric_name="DV01",
                primary_value=(
                    primary.dv01
                ),
                challenger_value=(
                    challenger.dv01
                ),
                tolerance=dv01_tolerance,
            )
        )

        cash_flow_comparison = (
            self._compare_cash_flows(
                bond=bond,
                challenger=challenger,
                price_tolerance=(
                    cash_flow_tolerance
                ),
            )
        )

        return BondBenchmarkResult(
            instrument_id=(
                primary.instrument_id
            ),

            price_comparison=(
                price_comparison
            ),

            yield_comparison=(
                yield_comparison
            ),

            macaulay_duration_comparison=(
                macaulay_duration_comparison
            ),

            modified_duration_comparison=(
                modified_duration_comparison
            ),

            convexity_comparison=(
                convexity_comparison
            ),

            dv01_comparison=(
                dv01_comparison
            ),

            cash_flow_comparison=(
                cash_flow_comparison
            ),
        )