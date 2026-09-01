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
from model_validation_platform.validators.benchmarking.bond_validation import (
    BondBenchmarkValidator,
)
from model_validation_platform.validators.benchmarking.quantlib_bond import (
    QuantLibBondChallenger,
)


VALUATION_DATE = date(
    2026,
    9,
    1,
)


def test_quantlib_matches_primary_engine():

    bond = FixedRateBond(
        instrument_id="VALIDATION_BOND",
        face_value=1_000_000.0,
        coupon_rate=0.05,
        issue_date=VALUATION_DATE,
        maturity_date=date(
            2031,
            9,
            1,
        ),
        coupon_frequency=2,
    )

    curve = ZeroRateCurve(
        curve_id="FLAT_CURVE",
        curve_date=VALUATION_DATE,
        compounding_frequency=2,
        points=[
            ZeroRatePoint(
                time_years=0.1,
                rate=0.0475,
            ),
            ZeroRatePoint(
                time_years=30.0,
                rate=0.0475,
            ),
        ],
    )

    primary_engine = (
        BondAnalyticsEngine()
    )

    primary_result = (
        primary_engine.analyze(
            bond=bond,
            curve=curve,
            valuation_date=(
                VALUATION_DATE
            ),
        )
    )

    challenger_engine = (
        QuantLibBondChallenger()
    )

    challenger_result = (
        challenger_engine.value(
            bond=bond,
            curve=curve,
            valuation_date=(
                VALUATION_DATE
            ),
        )
    )

    validator = (
        BondBenchmarkValidator()
    )

    result = validator.validate(
        bond=bond,
        primary=primary_result,
        challenger=challenger_result,
        price_tolerance=0.01,
        cash_flow_tolerance=0.01,
    )

    assert (
        result.cash_flow_comparison.dates_match
        is True
    )

    assert (
        result.cash_flow_comparison
        .max_amount_difference
        == pytest.approx(
            0.0,
            abs=0.01,
        )
    )

    assert (
        result.price_comparison
        .absolute_difference
        <= 0.01
    )

    assert (
        result.overall_passed
        is True
    )