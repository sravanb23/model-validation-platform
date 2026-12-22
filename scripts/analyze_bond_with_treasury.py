from model_validation_platform.analytics_engine.curves.bootstrap import (
    ParCurveBootstrapper,
)
from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsEngine,
)
from model_validation_platform.database.connection import (
    SessionLocal,
)
from model_validation_platform.database.repository import (
    MarketDataRepository,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)


# -------------------------------------------------
# Load persisted validated Treasury curve
# -------------------------------------------------

session = SessionLocal()

try:

    repository = MarketDataRepository(
        session
    )

    treasury_curve = (
        repository.get_latest_yield_curve(
            curve_id="UST_PAR_YIELD_CURVE",
            source=DataSource.US_TREASURY,
        )
    )

finally:
    session.close()


if treasury_curve is None:
    raise RuntimeError(
        "No persisted Treasury curve found."
    )


# -------------------------------------------------
# Bootstrap discount/zero curve
# -------------------------------------------------

bootstrap_result = (
    ParCurveBootstrapper()
    .bootstrap(
        treasury_curve
    )
)

zero_curve = (
    bootstrap_result.zero_curve
)

valuation_date = (
    zero_curve.curve_date
)


# -------------------------------------------------
# Build a 5-year fixed-rate bond
# -------------------------------------------------

maturity_date = (
    FixedRateBond._shift_months(
        valuation_date,
        60,
    )
)


bond = FixedRateBond(
    instrument_id="DEMO_5Y_USD_BOND",
    face_value=1_000_000.0,
    coupon_rate=0.05,
    issue_date=valuation_date,
    maturity_date=maturity_date,
    coupon_frequency=2,
)


# -------------------------------------------------
# Analyze
# -------------------------------------------------

engine = BondAnalyticsEngine()

result = engine.analyze(
    bond=bond,
    curve=zero_curve,
    valuation_date=valuation_date,
)


# -------------------------------------------------
# Report
# -------------------------------------------------

print(
    "Curve: real U.S. Treasury par yields. "
    "Bond: SYNTHETIC (hypothetical terms, not a real security)."
)
print()
print(
    "LIVE TREASURY-CURVE BOND ANALYTICS"
)
print("=" * 55)

print(
    f"Instrument:         "
    f"{result.instrument_id}"
)

print(
    f"Valuation Date:     "
    f"{result.valuation_date}"
)

print(
    f"Maturity Date:      "
    f"{bond.maturity_date}"
)

print(
    f"Coupon:             "
    f"{bond.coupon_rate * 100:.3f}%"
)

print(
    f"Face Value:         "
    f"${bond.face_value:,.2f}"
)

print()

print(
    f"Dirty Price:        "
    f"${result.dirty_price:,.2f}"
)

print(
    f"Price / 100:        "
    f"{result.price_per_100:.4f}"
)

print()

print(
    f"Yield to Maturity:  "
    f"{result.yield_to_maturity * 100:.4f}%"
)

print(
    f"Macaulay Duration:  "
    f"{result.macaulay_duration:.4f}"
)

print(
    f"Modified Duration:  "
    f"{result.modified_duration:.4f}"
)

print(
    f"Convexity:          "
    f"{result.convexity:.4f}"
)

print(
    f"DV01:               "
    f"${result.dv01:,.2f}"
)