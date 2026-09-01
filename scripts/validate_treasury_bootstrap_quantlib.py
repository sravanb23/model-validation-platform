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
from model_validation_platform.validators.benchmarking.curve_validation import (
    CurveBootstrapValidator,
)
from model_validation_platform.validators.benchmarking.quantlib_curve import (
    QuantLibParCurveChallenger,
)


# -------------------------------------------------
# Load persisted Treasury par curve
# -------------------------------------------------

session = SessionLocal()

try:

    repository = (
        MarketDataRepository(
            session
        )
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
# Primary bootstrap
# -------------------------------------------------

primary = (
    ParCurveBootstrapper()
    .bootstrap(
        treasury_curve
    )
)


# -------------------------------------------------
# Independent QuantLib bootstrap
# -------------------------------------------------

challenger = (
    QuantLibParCurveChallenger()
    .bootstrap(
        treasury_curve
    )
)


# -------------------------------------------------
# Validation
# -------------------------------------------------

validation = (
    CurveBootstrapValidator()
    .validate(
        primary=primary,
        challenger=challenger,
        discount_factor_tolerance=1e-8,
        zero_rate_tolerance_bps=1e-4,
        repricing_tolerance=1e-6,
    )
)


# -------------------------------------------------
# Report
# -------------------------------------------------

print()
print(
    "TREASURY CURVE CONSTRUCTION VALIDATION"
)

print("=" * 97)

print(
    f"Source Curve:     "
    f"{treasury_curve.curve_id}"
)

print(
    f"Curve Date:       "
    f"{treasury_curve.curve_date}"
)

print(
    f"Validation Nodes: "
    f"{validation.node_count}"
)

print()

print(
    f"{'Mat':>6}"
    f"{'Primary DF':>14}"
    f"{'QL DF':>14}"
    f"{'DF Diff':>14}"
    f"{'Zero Diff(bp)':>16}"
    f"{'Reprice Err':>14}"
    f"{'Status':>10}"
)

print("-" * 88)


display_maturities = {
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


for node in validation.nodes:

    if not any(
        abs(
            node.maturity_years
            - maturity
        ) < 1e-10
        for maturity
        in display_maturities
    ):
        continue

    status = (
        "PASS"
        if node.passed
        else "FAIL"
    )

    print(
        f"{node.maturity_years:>5.1f}Y"
        f"{node.primary_discount_factor:>14.10f}"
        f"{node.challenger_discount_factor:>14.10f}"
        f"{node.discount_factor_difference:>14.3e}"
        f"{node.zero_rate_difference_bps:>16.6f}"
        f"{node.challenger_repricing_error:>14.3e}"
        f"{status:>10}"
    )


print("-" * 88)

print()

print(
    f"Nodes Tested:                  "
    f"{validation.node_count}"
)

print(
    f"Passed:                        "
    f"{validation.passed_count}"
)

print(
    f"Failed:                        "
    f"{validation.failed_count}"
)

print()

print(
    f"Maximum Discount Factor Diff:  "
    f"{validation.max_discount_factor_difference:.12e}"
)

print(
    f"Maximum Zero Rate Diff:        "
    f"{validation.max_zero_rate_difference_bps:.8f} bp"
)

print(
    f"Maximum Helper Repricing Err:  "
    f"{validation.max_repricing_error:.12e}"
)

print()

print("=" * 97)

print(
    "OVERALL CURVE VALIDATION: "
    + (
        "PASS"
        if validation.overall_passed
        else "FAIL"
    )
)