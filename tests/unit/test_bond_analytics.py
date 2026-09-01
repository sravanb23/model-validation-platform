from datetime import date

import pytest

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
    ZeroRatePoint,
)
from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsEngine,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


VALUATION_DATE = date(
    2026,
    9,
    1,
)


def build_bond():

    return FixedRateBond(
        instrument_id="BOND_5Y",
        face_value=1000.0,
        coupon_rate=0.05,
        issue_date=VALUATION_DATE,
        maturity_date=date(
            2031,
            9,
            1,
        ),
        coupon_frequency=2,
    )


def build_flat_curve(
    rate: float,
):

    return ZeroRateCurve(
        curve_id="FLAT_TEST_CURVE",
        curve_date=VALUATION_DATE,
        compounding_frequency=2,
        points=[
            ZeroRatePoint(
                time_years=0.1,
                rate=rate,
            ),
            ZeroRatePoint(
                time_years=30.0,
                rate=rate,
            ),
        ],
    )


def test_yield_solver_round_trip():

    bond = build_bond()

    engine = BondAnalyticsEngine()

    expected_yield = 0.06

    price = engine.price_from_yield(
        bond=bond,
        valuation_date=VALUATION_DATE,
        yield_to_maturity=expected_yield,
    )

    solved_yield = (
        engine.yield_to_maturity(
            bond=bond,
            valuation_date=VALUATION_DATE,
            market_price=price,
        )
    )

    assert solved_yield == pytest.approx(
        expected_yield,
        abs=1e-10,
    )


def test_coupon_below_yield_trades_below_par():

    bond = build_bond()

    curve = build_flat_curve(
        0.06
    )

    engine = BondAnalyticsEngine()

    price = engine.price_from_curve(
        bond=bond,
        curve=curve,
        valuation_date=VALUATION_DATE,
    )

    assert price < bond.face_value


def test_flat_curve_recovers_same_ytm():

    bond = build_bond()

    curve = build_flat_curve(
        0.06
    )

    engine = BondAnalyticsEngine()

    result = engine.analyze(
        bond=bond,
        curve=curve,
        valuation_date=VALUATION_DATE,
    )

    assert (
        result.yield_to_maturity
        == pytest.approx(
            0.06,
            abs=1e-10,
        )
    )


def test_bond_risk_metrics_are_positive():

    bond = build_bond()

    curve = build_flat_curve(
        0.06
    )

    engine = BondAnalyticsEngine()

    result = engine.analyze(
        bond=bond,
        curve=curve,
        valuation_date=VALUATION_DATE,
    )

    assert result.dirty_price > 0

    assert (
        result.macaulay_duration
        > 0
    )

    assert (
        result.modified_duration
        > 0
    )

    assert result.convexity > 0

    assert result.dv01 > 0
    