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


CURVE_DATE = date(
    2026,
    9,
    1,
)


def build_flat_par_curve(
    rate_percent: float = 5.0,
) -> YieldCurve:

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
        source=DataSource.US_TREASURY,
        points=[
            YieldCurvePoint(
                tenor=tenor,
                tenor_months=months,
                rate=rate_percent,
            )
            for tenor, months
            in tenors.items()
        ],
    )


def test_flat_par_curve_bootstraps_flat_zero_curve():

    curve = build_flat_par_curve(
        5.0
    )

    bootstrapper = (
        ParCurveBootstrapper()
    )

    result = bootstrapper.bootstrap(
        curve
    )

    for point in result.points:

        assert (
            point.zero_rate_decimal
            == pytest.approx(
                0.05,
                abs=1e-10,
            )
        )


def test_discount_factors_decrease():

    curve = build_flat_par_curve(
        5.0
    )

    result = (
        ParCurveBootstrapper()
        .bootstrap(curve)
    )

    semiannual_points = [
        point
        for point in result.points
        if point.maturity_years >= 0.5
    ]

    discount_factors = [
        point.discount_factor
        for point in semiannual_points
    ]

    assert all(
        later < earlier
        for earlier, later
        in zip(
            discount_factors[:-1],
            discount_factors[1:],
        )
    )


def test_bootstrapped_curve_reprices_par():

    curve = build_flat_par_curve(
        5.0
    )

    result = (
        ParCurveBootstrapper()
        .bootstrap(curve)
    )

    point_lookup = {
        point.maturity_years:
            point.discount_factor
        for point in result.points
    }

    maturity = 5.0

    frequency = 2

    coupon = (
        0.05 / frequency
    )

    periods = int(
        maturity * frequency
    )

    price = sum(
        coupon
        * point_lookup[
            period / frequency
        ]
        for period
        in range(
            1,
            periods + 1,
        )
    )

    price += point_lookup[
        maturity
    ]

    assert price == pytest.approx(
        1.0,
        abs=1e-10,
    )


def test_zero_curve_discount_factor_matches_bootstrap():

    curve = build_flat_par_curve(
        5.0
    )

    result = (
        ParCurveBootstrapper()
        .bootstrap(curve)
    )

    bootstrap_point = next(
        point
        for point in result.points
        if point.maturity_years
        == 5.0
    )

    curve_discount_factor = (
        result.zero_curve.discount_factor(
            5.0
        )
    )

    assert curve_discount_factor == pytest.approx(
        bootstrap_point.discount_factor,
        abs=1e-12,
    )

def test_real_treasury_curve_bootstraps_60_semiannual_nodes(
    ust_par_curve_2026_08_31,
):
    """
    REAL data (Treasury 2026-08-31, tests/conftest.py). Backs the README's
    "60 semiannual nodes, 6M-30Y" figure.
    """

    result = ParCurveBootstrapper().bootstrap(ust_par_curve_2026_08_31)

    maturities = [point.maturity_years for point in result.points]

    # Bill points below 6M (1M, 2M, 3M, 4M) come first, then the
    # 60 semiannual bootstrap nodes 0.5, 1.0, ..., 30.0.
    assert maturities[:4] == pytest.approx([1 / 12, 2 / 12, 3 / 12, 4 / 12])
    assert maturities[4:] == [k / 2 for k in range(1, 61)]
    assert len(maturities) == 64
    assert all(
        later.discount_factor < earlier.discount_factor
        for earlier, later in zip(result.points, result.points[1:])
    )
