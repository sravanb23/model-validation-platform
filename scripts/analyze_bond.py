from datetime import date

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
    ZeroRatePoint,
)
from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsEngine,
)
from model_validation_platform.market_data.synthetic import (
    print_synthetic_banner,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


print_synthetic_banner(
    "made-up zero curve and hypothetical bond"
)


valuation_date = date(
    2026,
    9,
    1,
)


bond = FixedRateBond(
    instrument_id="DEMO_USD_BOND",
    face_value=1_000_000,
    coupon_rate=0.05,
    issue_date=valuation_date,
    maturity_date=date(
        2031,
        9,
        1,
    ),
    coupon_frequency=2,
)


curve = ZeroRateCurve(
    curve_id="SYNTHETIC_DEMO_ZERO_CURVE",
    curve_date=valuation_date,
    compounding_frequency=2,
    points=[
        ZeroRatePoint(
            time_years=0.25,
            rate=0.0400,
        ),
        ZeroRatePoint(
            time_years=0.50,
            rate=0.0410,
        ),
        ZeroRatePoint(
            time_years=1.00,
            rate=0.0420,
        ),
        ZeroRatePoint(
            time_years=2.00,
            rate=0.0440,
        ),
        ZeroRatePoint(
            time_years=3.00,
            rate=0.0450,
        ),
        ZeroRatePoint(
            time_years=5.00,
            rate=0.0475,
        ),
        ZeroRatePoint(
            time_years=7.00,
            rate=0.0480,
        ),
        ZeroRatePoint(
            time_years=10.00,
            rate=0.0490,
        ),
        ZeroRatePoint(
            time_years=20.00,
            rate=0.0500,
        ),
        ZeroRatePoint(
            time_years=30.00,
            rate=0.0510,
        ),
    ],
)


engine = BondAnalyticsEngine()

result = engine.analyze(
    bond=bond,
    curve=curve,
    valuation_date=valuation_date,
)


print()
print("FIXED-RATE BOND ANALYTICS")
print("=" * 45)

print(
    f"Instrument:          "
    f"{result.instrument_id}"
)

print(
    f"Valuation Date:      "
    f"{result.valuation_date}"
)

print(
    f"Cash Flows:          "
    f"{result.cash_flow_count}"
)

print()

print(
    f"Dirty Price:         "
    f"${result.dirty_price:,.2f}"
)

print(
    f"Price / 100:         "
    f"{result.price_per_100:.4f}"
)

print()

print(
    f"Yield to Maturity:   "
    f"{result.yield_to_maturity * 100:.4f}%"
)

print(
    f"Macaulay Duration:   "
    f"{result.macaulay_duration:.4f}"
)

print(
    f"Modified Duration:   "
    f"{result.modified_duration:.4f}"
)

print(
    f"Convexity:           "
    f"{result.convexity:.4f}"
)

print(
    f"DV01:                "
    f"${result.dv01:,.2f}"
)