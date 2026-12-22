from datetime import date

import pytest

from model_validation_platform.analytics_engine.curves.bootstrap import (
    ParCurveBootstrapper,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)
from model_validation_platform.validators.benchmarking.curve_validation import (
    CurveBootstrapValidator,
)
from model_validation_platform.validators.benchmarking.quantlib_curve import (
    QuantLibParCurveChallenger,
)


CURVE_DATE = date(
    2026,
    9,
    1,
)


def build_flat_par_curve() -> YieldCurve:

    tenors = {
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

    return YieldCurve(
        curve_id="TEST_PAR_CURVE",
        curve_date=CURVE_DATE,
        source=(
            DataSource.US_TREASURY
        ),
        points=[
            YieldCurvePoint(
                tenor=tenor,
                tenor_months=months,
                rate=5.0,
            )
            for tenor, months
            in tenors.items()
        ],
    )


def test_quantlib_curve_challenger_matches_primary():

    curve = build_flat_par_curve()

    primary = (
        ParCurveBootstrapper()
        .bootstrap(
            curve
        )
    )

    challenger = (
        QuantLibParCurveChallenger()
        .bootstrap(
            curve
        )
    )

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

    assert challenger.point_count == 60

    assert validation.node_count == 60

    assert validation.failed_count == 0

    assert validation.overall_passed is True

    assert (
        validation.max_discount_factor_difference
        <= 1e-8
    )

    assert (
        validation.max_zero_rate_difference_bps
        <= 1e-4
    )

    assert (
        validation.max_repricing_error
        <= 1e-6
    )

def test_quantlib_curve_challenger_matches_primary_on_real_curve(
    ust_par_curve_2026_08_31,
):
    """
    REAL data: Treasury par curve of 2026-08-31 (tests/conftest.py).
    Backs the README's "60 / 60 nodes" figure at the same tolerances as the
    synthetic flat-curve test above.
    """

    primary = ParCurveBootstrapper().bootstrap(ust_par_curve_2026_08_31)
    challenger = QuantLibParCurveChallenger().bootstrap(
        ust_par_curve_2026_08_31
    )

    validation = CurveBootstrapValidator().validate(
        primary=primary,
        challenger=challenger,
        discount_factor_tolerance=1e-8,
        zero_rate_tolerance_bps=1e-4,
        repricing_tolerance=1e-6,
    )

    assert validation.node_count == 60
    assert validation.passed_count == 60
    assert validation.failed_count == 0
    assert validation.overall_passed is True


def test_node_date_mismatch_is_rejected(ust_par_curve_2026_08_31):
    """Zero rates are only comparable when both nodes sit on the same date."""

    primary = ParCurveBootstrapper().bootstrap(ust_par_curve_2026_08_31)
    challenger = QuantLibParCurveChallenger().bootstrap(
        ust_par_curve_2026_08_31
    )

    shifted = challenger.points[3].model_copy(
        update={"maturity_date": date(2028, 8, 30)}
    )
    tampered = challenger.model_copy(
        update={
            "points": challenger.points[:3]
            + [shifted]
            + challenger.points[4:]
        }
    )

    with pytest.raises(ValueError, match="Node date mismatch at 2.0Y"):
        CurveBootstrapValidator().validate(
            primary=primary, challenger=tampered
        )
