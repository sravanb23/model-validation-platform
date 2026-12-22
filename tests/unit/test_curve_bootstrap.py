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

    # SYNTHETIC flat par curve.
    return YieldCurve(
        curve_id="TEST_PAR_CURVE",
        curve_date=CURVE_DATE,
        source=DataSource.SYNTHETIC,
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


def test_flat_par_curve_gives_exact_period_discount_factors():
    """
    Known answer: on a flat 5% semiannual par curve the discount factor for
    the k-th coupon date is 1.025**-k. Each node sits on its actual coupon
    date, and its zero rate is that factor expressed on the ACT/365 axis:
    z = 2 * (DF**(-1 / (2 t)) - 1), which equals 5% only where t == k/2.
    """

    result = ParCurveBootstrapper().bootstrap(build_flat_par_curve(5.0))

    semiannual = [p for p in result.points if p.maturity_years >= 0.5]

    assert len(semiannual) == 60

    for k, point in enumerate(semiannual, start=1):
        assert point.maturity_years == k / 2
        assert point.discount_factor == pytest.approx(1.025**-k, abs=1e-12)

        expected_t = (point.maturity_date - CURVE_DATE).days / 365.0
        assert point.time_years == expected_t
        assert point.zero_rate_decimal == pytest.approx(
            2.0 * (point.discount_factor ** (-1.0 / (2.0 * expected_t)) - 1.0),
            abs=1e-14,
        )

    # 2027-09-01 is exactly 365 days out: the zero rate is exactly 5%.
    one_year = semiannual[1]
    assert one_year.maturity_date == date(2027, 9, 1)
    assert one_year.time_years == 1.0
    assert one_year.zero_rate_decimal == pytest.approx(0.05, abs=1e-12)


def test_nodes_sit_on_actual_coupon_dates_with_end_of_month():
    # Month-end curve date: nodes keep the month end, including leap February.
    curve = build_flat_par_curve(5.0).model_copy(
        update={"curve_date": date(2026, 8, 31)}
    )

    result = ParCurveBootstrapper().bootstrap(curve)

    dates = {
        point.maturity_years: point.maturity_date for point in result.points
    }

    assert dates[1 / 12] == date(2026, 9, 30)
    assert dates[0.5] == date(2027, 2, 28)
    assert dates[1.0] == date(2027, 8, 31)
    assert dates[1.5] == date(2028, 2, 29)
    assert dates[5.0] == date(2031, 8, 31)
    assert dates[30.0] == date(2056, 8, 31)


def test_short_end_quotes_keep_nominal_discount_factors():
    """Quotes at or below 6M: DF = (1 + r/2)**(-2m) for nominal maturity m,
    placed at the actual date."""

    result = ParCurveBootstrapper().bootstrap(build_flat_par_curve(5.0))

    for point in result.points:
        if point.maturity_years <= 0.5:
            assert point.discount_factor == pytest.approx(
                1.025 ** (-2.0 * point.maturity_years), abs=1e-14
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
            bootstrap_point.time_years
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
