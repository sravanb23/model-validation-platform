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
from model_validation_platform.validators.benchmarking.bond_validation import (
    BondBenchmarkValidator,
)
from model_validation_platform.validators.benchmarking.quantlib_bond import (
    QuantLibBondChallenger,
)


# -------------------------------------------------
# Load persisted Treasury curve
# -------------------------------------------------

session = SessionLocal()

try:

    repository = MarketDataRepository(
        session
    )

    treasury_curve = (
        repository.get_latest_yield_curve(
            curve_id=(
                "UST_PAR_YIELD_CURVE"
            ),
            source=(
                DataSource.US_TREASURY
            ),
        )
    )

finally:
    session.close()


if treasury_curve is None:
    raise RuntimeError(
        "No persisted Treasury curve found."
    )


# -------------------------------------------------
# Bootstrap zero curve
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
# Build test bond
# -------------------------------------------------

maturity_date = (
    FixedRateBond._shift_months(
        valuation_date,
        60,
        preserve_end_of_month=(
            FixedRateBond._is_month_end(
                valuation_date
            )
        ),
    )
)


bond = FixedRateBond(
    instrument_id="MODEL_VALIDATION_5Y_BOND",
    face_value=1_000_000.0,
    coupon_rate=0.05,
    issue_date=valuation_date,
    maturity_date=maturity_date,
    coupon_frequency=2,
)


# -------------------------------------------------
# Primary model
# -------------------------------------------------

primary_engine = (
    BondAnalyticsEngine()
)

primary = primary_engine.analyze(
    bond=bond,
    curve=zero_curve,
    valuation_date=valuation_date,
)


# -------------------------------------------------
# Independent challenger
# -------------------------------------------------

challenger_engine = (
    QuantLibBondChallenger()
)

challenger = (
    challenger_engine.value(
        bond=bond,
        # Raw par quotes: the challenger builds its
        # own curve (it never sees the primary curve).
        par_curve=treasury_curve,
        valuation_date=valuation_date,
    )
)


# -------------------------------------------------
# Validation
# -------------------------------------------------

validator = BondBenchmarkValidator()

validation = validator.validate(
    bond=bond,
    primary=primary,
    challenger=challenger,
    price_tolerance=0.01,
    cash_flow_tolerance=0.01,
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
    "FIXED-RATE BOND MODEL VALIDATION"
)
print("=" * 65)

print(
    f"Instrument:       "
    f"{validation.instrument_id}"
)

print(
    f"Valuation Date:   "
    f"{valuation_date}"
)

print()

print("PRIMARY ENGINE")
print("-" * 40)

print(
    f"Dirty Price:      "
    f"${primary.dirty_price:,.6f}"
)

print()

print("QUANTLIB CHALLENGER")
print("-" * 40)

print(
    f"Dirty Price:      "
    f"${challenger.dirty_price:,.6f}"
)

print()

print("PRICE VALIDATION")
print("-" * 40)

print(
    f"Difference:       "
    f"${validation.price_comparison.absolute_difference:,.8f}"
)

print(
    f"Tolerance:        "
    f"${validation.price_comparison.tolerance:,.8f}"
)

print(
    "Status:           "
    + (
        "PASS"
        if validation.price_comparison.passed
        else "FAIL"
    )
)

print()

print("CASH-FLOW VALIDATION")
print("-" * 40)

print(
    f"Primary Count:    "
    f"{validation.cash_flow_comparison.primary_count}"
)

print(
    f"Challenger Count: "
    f"{validation.cash_flow_comparison.challenger_count}"
)

print(
    f"Dates Match:      "
    f"{validation.cash_flow_comparison.dates_match}"
)

print(
    f"Max Difference:   "
    f"${validation.cash_flow_comparison.max_amount_difference:,.8f}"
)

print(
    "Status:           "
    + (
        "PASS"
        if validation.cash_flow_comparison.passed
        else "FAIL"
    )
)

print()
print("=" * 65)

print()
print("RISK ANALYTICS VALIDATION")
print("-" * 65)

comparisons = [
    (
        "Yield to Maturity",
        validation.yield_comparison,
        100.0,
        "%",
    ),
    (
        "Macaulay Duration",
        validation.macaulay_duration_comparison,
        1.0,
        "",
    ),
    (
        "Modified Duration",
        validation.modified_duration_comparison,
        1.0,
        "",
    ),
    (
        "Convexity",
        validation.convexity_comparison,
        1.0,
        "",
    ),
    (
        "DV01",
        validation.dv01_comparison,
        1.0,
        "$",
    ),
]


print(
    f"{'Metric':<22}"
    f"{'Primary':>14}"
    f"{'Challenger':>14}"
    f"{'Difference':>14}"
    f"{'Status':>10}"
)

print("-" * 74)


for (
    label,
    comparison,
    scale,
    suffix,
) in comparisons:

    primary_value = (
        comparison.primary_value
        * scale
    )

    challenger_value = (
        comparison.challenger_value
        * scale
    )

    difference = (
        comparison.absolute_difference
        * scale
    )

    print(
        f"{label:<22}"
        f"{primary_value:>14.8f}"
        f"{challenger_value:>14.8f}"
        f"{difference:>14.8f}"
        f"{'PASS' if comparison.passed else 'FAIL':>10}"
    )

print()
print(
    "Note: a price gap of ~$100 per 1,000,000 face is an open "
    "finding in the PRIMARY model (ROADMAP.md, finding P1): its "
    "bootstrap uses a nominal k/2-year time grid while its pricer "
    "uses ACT/365 time."
)
print(
    "OVERALL MODEL VALIDATION: "
    + (
        "PASS"
        if validation.overall_passed
        else "FAIL"
    )
)