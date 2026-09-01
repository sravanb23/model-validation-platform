from datetime import timedelta

from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)
from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)
from model_validation_platform.market_data.validation.quality import (
    YieldCurveQualityEngine,
)
from model_validation_platform.market_data.validation.treasury_fred import (
    TreasuryFredValidator,
)


fred = FredProvider()
treasury = TreasuryProvider()


# -------------------------------------------------
# Load latest Treasury curve
# -------------------------------------------------

current_curve = treasury.get_curve()

as_of_date = current_curve.curve_date


# -------------------------------------------------
# Load previous available Treasury curve
# -------------------------------------------------

previous_search_date = (
    current_curve.curve_date
    - timedelta(days=1)
)

previous_curve = treasury.get_curve(
    as_of_date=previous_search_date
)


# -------------------------------------------------
# Cross-source validation
# -------------------------------------------------

cross_source_validator = TreasuryFredValidator(
    fred_provider=fred,
    treasury_provider=treasury,
)

cross_source_result = (
    cross_source_validator.compare_curve(
        as_of_date=as_of_date,
        tolerance_bps=2.0,
    )
)


# -------------------------------------------------
# Run quality engine
# -------------------------------------------------

engine = YieldCurveQualityEngine(
    max_age_days=3,
    extreme_move_threshold_bps=100.0,
)

report = engine.run(
    curve=current_curve,
    previous_curve=previous_curve,
    cross_source_result=cross_source_result,
    as_of_date=as_of_date,
)


# -------------------------------------------------
# Print report
# -------------------------------------------------

print()
print("MARKET DATA QUALITY REPORT")
print("=" * 70)

print(
    f"Dataset:       {report.dataset_id}"
)

print(
    f"As Of:         {report.as_of_date}"
)

print(
    f"Curve Date:    {current_curve.curve_date}"
)

print(
    f"Previous Date: {previous_curve.curve_date}"
)

print()

print(
    f"{'Control':<30}"
    f"{'Status':<10}"
    f"{'Metric':>12}"
)

print("-" * 55)

for check in report.checks:

    metric = (
        "-"
        if check.metric is None
        else str(check.metric)
    )

    print(
        f"{check.check_name:<30}"
        f"{check.status.value:<10}"
        f"{metric:>12}"
    )

    if (
        check.status.value == "FAIL"
        and check.details
    ):
        print(
            f"    Details: {check.details}"
        )

print("-" * 55)

print()
print(
    f"Controls Run:     {len(report.checks)}"
)

print(
    f"Passed:           {report.passed_count}"
)

print(
    f"Failed:           {report.failed_count}"
)

print(
    f"Skipped:          {report.skipped_count}"
)

print()

print(
    "OVERALL DATA QUALITY: "
    + (
        "PASS"
        if report.overall_passed
        else "FAIL"
    )
)