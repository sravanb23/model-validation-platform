from datetime import date
from enum import Enum
from math import isfinite

from pydantic import BaseModel, Field

from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
)
from model_validation_platform.market_data.validation.treasury_fred import (
    YieldCurveValidationResult,
)


class QualityStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"


class DataQualityCheckResult(BaseModel):
    """
    Result of one market-data quality control.
    """

    check_name: str
    status: QualityStatus

    message: str

    metric: float | int | str | None = None
    threshold: float | int | str | None = None

    details: dict = Field(default_factory=dict)


class DataQualityReport(BaseModel):
    """
    Collection of quality-control results for one dataset.
    """

    dataset_id: str
    as_of_date: date

    checks: list[DataQualityCheckResult] = Field(
        default_factory=list
    )

    @property
    def passed_count(self) -> int:
        return sum(
            check.status == QualityStatus.PASS
            for check in self.checks
        )

    @property
    def failed_count(self) -> int:
        return sum(
            check.status == QualityStatus.FAIL
            for check in self.checks
        )

    @property
    def skipped_count(self) -> int:
        return sum(
            check.status == QualityStatus.SKIP
            for check in self.checks
        )

    @property
    def overall_passed(self) -> bool:
        return (
            len(self.checks) > 0
            and self.failed_count == 0
        )


class YieldCurveQualityEngine:
    """
    Runs market-data quality controls against a yield curve.
    """

    def __init__(
        self,
        required_tenors: set[str] | None = None,
        max_age_days: int = 3,
        extreme_move_threshold_bps: float = 100.0,
    ):
        self.required_tenors = required_tenors or {
            "1M",
            "2M",
            "3M",
            "4M",
            "6M",
            "1Y",
            "2Y",
            "3Y",
            "5Y",
            "7Y",
            "10Y",
            "20Y",
            "30Y",
        }

        self.max_age_days = max_age_days
        self.extreme_move_threshold_bps = (
            extreme_move_threshold_bps
        )

    def run(
        self,
        *,
        curve: YieldCurve,
        as_of_date: date,
        previous_curve: YieldCurve | None = None,
        cross_source_result: YieldCurveValidationResult | None = None,
    ) -> DataQualityReport:

        checks = [
            self._check_completeness(curve),
            self._check_freshness(
                curve=curve,
                as_of_date=as_of_date,
            ),
            self._check_duplicates(curve),
            self._check_finite_values(curve),
            self._check_tenor_coverage(curve),
            self._check_extreme_moves(
                curve=curve,
                previous_curve=previous_curve,
            ),
            self._check_cross_source(
                cross_source_result
            ),
        ]

        return DataQualityReport(
            dataset_id=curve.curve_id,
            as_of_date=as_of_date,
            checks=checks,
        )

    def _check_completeness(
        self,
        curve: YieldCurve,
    ) -> DataQualityCheckResult:

        if not curve.points:
            return DataQualityCheckResult(
                check_name="Completeness",
                status=QualityStatus.FAIL,
                message="Yield curve contains no observations.",
                metric=0,
            )

        return DataQualityCheckResult(
            check_name="Completeness",
            status=QualityStatus.PASS,
            message=(
                f"Yield curve contains "
                f"{curve.point_count} observations."
            ),
            metric=curve.point_count,
        )

    def _check_freshness(
        self,
        *,
        curve: YieldCurve,
        as_of_date: date,
    ) -> DataQualityCheckResult:

        age_days = (
            as_of_date - curve.curve_date
        ).days

        if age_days < 0:
            return DataQualityCheckResult(
                check_name="Freshness",
                status=QualityStatus.FAIL,
                message=(
                    "Curve date is later than the "
                    "requested as-of date."
                ),
                metric=age_days,
                threshold=self.max_age_days,
            )

        passed = age_days <= self.max_age_days

        return DataQualityCheckResult(
            check_name="Freshness",
            status=(
                QualityStatus.PASS
                if passed
                else QualityStatus.FAIL
            ),
            message=(
                f"Curve is {age_days} calendar day(s) old."
            ),
            metric=age_days,
            threshold=self.max_age_days,
        )

    def _check_duplicates(
        self,
        curve: YieldCurve,
    ) -> DataQualityCheckResult:

        tenors = [
            point.tenor
            for point in curve.points
        ]

        duplicates = sorted({
            tenor
            for tenor in tenors
            if tenors.count(tenor) > 1
        })

        if duplicates:
            return DataQualityCheckResult(
                check_name="Duplicate Tenors",
                status=QualityStatus.FAIL,
                message="Duplicate curve tenors detected.",
                metric=len(duplicates),
                details={
                    "duplicates": duplicates
                },
            )

        return DataQualityCheckResult(
            check_name="Duplicate Tenors",
            status=QualityStatus.PASS,
            message="No duplicate tenors detected.",
            metric=0,
        )

    def _check_finite_values(
        self,
        curve: YieldCurve,
    ) -> DataQualityCheckResult:

        invalid = [
            point.tenor
            for point in curve.points
            if not isfinite(point.rate)
        ]

        if invalid:
            return DataQualityCheckResult(
                check_name="Finite Values",
                status=QualityStatus.FAIL,
                message="Non-finite yield values detected.",
                metric=len(invalid),
                details={
                    "invalid_tenors": invalid
                },
            )

        return DataQualityCheckResult(
            check_name="Finite Values",
            status=QualityStatus.PASS,
            message="All curve values are finite.",
            metric=0,
        )

    def _check_tenor_coverage(
        self,
        curve: YieldCurve,
    ) -> DataQualityCheckResult:

        available = {
            point.tenor
            for point in curve.points
        }

        missing = sorted(
            self.required_tenors - available
        )

        if missing:
            return DataQualityCheckResult(
                check_name="Tenor Coverage",
                status=QualityStatus.FAIL,
                message="Required curve tenors are missing.",
                metric=len(missing),
                threshold=len(self.required_tenors),
                details={
                    "missing_tenors": missing
                },
            )

        return DataQualityCheckResult(
            check_name="Tenor Coverage",
            status=QualityStatus.PASS,
            message="All required tenors are present.",
            metric=len(available),
            threshold=len(self.required_tenors),
        )

    def _check_extreme_moves(
        self,
        *,
        curve: YieldCurve,
        previous_curve: YieldCurve | None,
    ) -> DataQualityCheckResult:

        if previous_curve is None:
            return DataQualityCheckResult(
                check_name="Extreme Move Detection",
                status=QualityStatus.SKIP,
                message=(
                    "Previous curve not supplied; "
                    "daily-move control skipped."
                ),
            )

        previous_rates = {
            point.tenor: point.rate
            for point in previous_curve.points
        }

        extreme_moves = {}

        for point in curve.points:

            if point.tenor not in previous_rates:
                continue

            move_bps = (
                point.rate
                - previous_rates[point.tenor]
            ) * 100

            if (
                abs(move_bps)
                > self.extreme_move_threshold_bps
            ):
                extreme_moves[point.tenor] = round(
                    move_bps,
                    6,
                )

        if extreme_moves:
            return DataQualityCheckResult(
                check_name="Extreme Move Detection",
                status=QualityStatus.FAIL,
                message=(
                    "One or more tenors exceeded the "
                    "daily-move threshold."
                ),
                metric=len(extreme_moves),
                threshold=(
                    self.extreme_move_threshold_bps
                ),
                details={
                    "moves_bps": extreme_moves
                },
            )

        return DataQualityCheckResult(
            check_name="Extreme Move Detection",
            status=QualityStatus.PASS,
            message=(
                "No tenor exceeded the "
                "daily-move threshold."
            ),
            metric=0,
            threshold=self.extreme_move_threshold_bps,
        )

    def _check_cross_source(
        self,
        result: YieldCurveValidationResult | None,
    ) -> DataQualityCheckResult:

        if result is None:
            return DataQualityCheckResult(
                check_name="Cross-Source Comparison",
                status=QualityStatus.SKIP,
                message=(
                    "Cross-source validation result "
                    "was not supplied."
                ),
            )

        if result.overall_passed:
            return DataQualityCheckResult(
                check_name="Cross-Source Comparison",
                status=QualityStatus.PASS,
                message=(
                    "FRED and Treasury values are "
                    "within configured tolerance."
                ),
                metric=result.max_difference_bps,
                threshold=result.tolerance_bps,
            )

        failed_tenors = [
            comparison.field
            for comparison in result.comparisons
            if not comparison.passed
        ]

        return DataQualityCheckResult(
            check_name="Cross-Source Comparison",
            status=QualityStatus.FAIL,
            message=(
                "Cross-source discrepancies exceeded "
                "configured tolerance."
            ),
            metric=result.max_difference_bps,
            threshold=result.tolerance_bps,
            details={
                "failed_tenors": failed_tenors
            },
        )