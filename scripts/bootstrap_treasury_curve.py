from model_validation_platform.analytics_engine.curves.bootstrap import (
    ParCurveBootstrapper,
)
from model_validation_platform.database.connection import (
    SessionLocal,
)
from model_validation_platform.database.repository import (
    MarketDataRepository,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)


session = SessionLocal()

try:

    repository = (
        MarketDataRepository(
            session
        )
    )

    treasury_curve = (
        repository.get_latest_yield_curve(
            curve_id="UST_PAR_YIELD_CURVE",
            source=(
                DataSource.US_TREASURY
            ),
        )
    )

finally:
    session.close()


if treasury_curve is None:
    raise RuntimeError(
        "No persisted Treasury curve was found. "
        "Run persist_treasury_quality.py first."
    )


bootstrapper = (
    ParCurveBootstrapper(
        compounding_frequency=2
    )
)

result = bootstrapper.bootstrap(
    treasury_curve
)


print()
print(
    "TREASURY PAR CURVE BOOTSTRAP"
)
print("=" * 72)

print(
    f"Source Curve: "
    f"{result.source_curve_id}"
)

print(
    f"Curve Date:   "
    f"{result.curve_date}"
)

print(
    f"Compounding:  "
    f"{result.compounding_frequency}x/year"
)

print()

print(
    f"{'Maturity':>10}"
    f"{'Node Date':>12}"
    f"{'Par Yield':>15}"
    f"{'Zero Rate':>15}"
    f"{'Discount Factor':>20}"
)

print("-" * 72)


display_maturities = {
    1 / 12,
    3 / 12,
    0.5,
    1.0,
    1.5,
    2.0,
    3.0,
    5.0,
    7.0,
    10.0,
    20.0,
    30.0,
}


for point in result.points:

    if not any(
        abs(
            point.maturity_years
            - maturity
        ) < 1e-8
        for maturity
        in display_maturities
    ):
        continue

    print(
        f"{point.maturity_years:>9.3f}Y"
        f"  {point.maturity_date}"
        f"{point.par_rate_decimal * 100:>14.4f}%"
        f"{point.zero_rate_decimal * 100:>14.4f}%"
        f"{point.discount_factor:>20.8f}"
    )


print()
print(
    "Zero rates: semiannual compounding, ACT/365 time "
    "from the curve date to each node's actual date."
)
print(
    f"Bootstrap Points: "
    f"{len(result.points)}"
)