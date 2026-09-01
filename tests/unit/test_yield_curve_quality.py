from datetime import date

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)
from model_validation_platform.market_data.validation.quality import (
    QualityStatus,
    YieldCurveQualityEngine,
)


TENORS = {
    "1M": 1,
    "2M": 2,
    "3M": 3,
    "4M": 4,
    "6M": 6,
    "1Y": 12,
    "2Y": 24,
    "3Y": 36,
    "5Y": 60,
    "7Y": 84,
    "10Y": 120,
    "20Y": 240,
    "30Y": 360,
}


def build_curve(
    curve_date: date,
    rate_shift: float = 0.0,
) -> YieldCurve:

    return YieldCurve(
        curve_id="UST_PAR_YIELD_CURVE",
        curve_date=curve_date,
        source=DataSource.US_TREASURY,
        points=[
            YieldCurvePoint(
                tenor=tenor,
                tenor_months=months,
                rate=4.00 + rate_shift,
            )
            for tenor, months
            in TENORS.items()
        ],
    )


def get_check(report, name):

    return next(
        check
        for check in report.checks
        if check.check_name == name
    )


def test_quality_report_passes_basic_checks():

    curve = build_curve(
        date(2026, 8, 31)
    )

    engine = YieldCurveQualityEngine()

    report = engine.run(
        curve=curve,
        as_of_date=date(2026, 9, 1),
    )

    assert report.failed_count == 0
    assert report.overall_passed is True

    assert (
        get_check(
            report,
            "Completeness",
        ).status
        == QualityStatus.PASS
    )

    assert (
        get_check(
            report,
            "Freshness",
        ).status
        == QualityStatus.PASS
    )

    assert (
        get_check(
            report,
            "Tenor Coverage",
        ).status
        == QualityStatus.PASS
    )


def test_missing_tenor_fails():

    curve = build_curve(
        date(2026, 8, 31)
    )

    curve.points = [
        point
        for point in curve.points
        if point.tenor != "10Y"
    ]

    engine = YieldCurveQualityEngine()

    report = engine.run(
        curve=curve,
        as_of_date=date(2026, 9, 1),
    )

    result = get_check(
        report,
        "Tenor Coverage",
    )

    assert result.status == QualityStatus.FAIL
    assert "10Y" in result.details[
        "missing_tenors"
    ]

    assert report.overall_passed is False


def test_stale_curve_fails():

    curve = build_curve(
        date(2026, 8, 20)
    )

    engine = YieldCurveQualityEngine(
        max_age_days=3
    )

    report = engine.run(
        curve=curve,
        as_of_date=date(2026, 9, 1),
    )

    result = get_check(
        report,
        "Freshness",
    )

    assert result.status == QualityStatus.FAIL
    assert report.overall_passed is False


def test_extreme_move_is_detected():

    previous_curve = build_curve(
        date(2026, 8, 28)
    )

    current_curve = build_curve(
        date(2026, 8, 31)
    )

    for point in current_curve.points:
        if point.tenor == "10Y":
            point.rate += 1.50

    engine = YieldCurveQualityEngine(
        extreme_move_threshold_bps=100.0
    )

    report = engine.run(
        curve=current_curve,
        previous_curve=previous_curve,
        as_of_date=date(2026, 8, 31),
    )

    result = get_check(
        report,
        "Extreme Move Detection",
    )

    assert result.status == QualityStatus.FAIL

    assert (
        result.details["moves_bps"]["10Y"]
        == 150.0
    )