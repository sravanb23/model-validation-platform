from datetime import timedelta

from model_validation_platform.database.connection import (
    SessionLocal,
    init_database,
)
from model_validation_platform.database.repository import (
    MarketDataRepository,
)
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


# -------------------------------------------------
# Initialize persistence
# -------------------------------------------------

init_database()


# -------------------------------------------------
# Providers
# -------------------------------------------------

fred = FredProvider()

treasury = TreasuryProvider()


# -------------------------------------------------
# Current Treasury curve
# -------------------------------------------------

current_curve = treasury.get_curve()

as_of_date = current_curve.curve_date


# -------------------------------------------------
# Previous Treasury curve
# -------------------------------------------------

previous_curve = treasury.get_curve(
    as_of_date=(
        current_curve.curve_date
        - timedelta(days=1)
    )
)


# -------------------------------------------------
# Cross-source validation
# -------------------------------------------------

cross_source_validator = (
    TreasuryFredValidator(
        fred_provider=fred,
        treasury_provider=treasury,
    )
)

cross_source_result = (
    cross_source_validator.compare_curve(
        as_of_date=as_of_date,
        tolerance_bps=2.0,
    )
)


# -------------------------------------------------
# Data quality
# -------------------------------------------------

quality_engine = YieldCurveQualityEngine(
    max_age_days=3,
    extreme_move_threshold_bps=100.0,
)

quality_report = quality_engine.run(
    curve=current_curve,
    previous_curve=previous_curve,
    cross_source_result=cross_source_result,
    as_of_date=as_of_date,
)


# -------------------------------------------------
# Persistence
# -------------------------------------------------

session = SessionLocal()

try:

    repository = MarketDataRepository(
        session
    )

    run_id = (
        repository.save_yield_curve_run(
            provider="US_TREASURY",
            curve=current_curve,
            quality_report=quality_report,
            requested_end=as_of_date,
        )
    )

finally:
    session.close()


print()
print("MARKET DATA INGESTION COMPLETE")
print("=" * 45)

print(
    f"Run ID:       {run_id}"
)

print(
    f"Dataset:      {current_curve.curve_id}"
)

print(
    f"Curve Date:   {current_curve.curve_date}"
)

print(
    f"Rows Stored:  {current_curve.point_count}"
)

print(
    "Data Quality: "
    + (
        "PASS"
        if quality_report.overall_passed
        else "FAIL"
    )
)