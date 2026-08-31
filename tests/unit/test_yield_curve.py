from datetime import date

import pytest

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)


def test_yield_curve_creation():
    curve = YieldCurve(
        curve_id="UST_PAR_YIELD_CURVE",
        curve_date=date(2026, 8, 28),
        source=DataSource.US_TREASURY,
        points=[
            YieldCurvePoint(
                tenor="2Y",
                tenor_months=24,
                rate=4.10,
            ),
            YieldCurvePoint(
                tenor="10Y",
                tenor_months=120,
                rate=4.25,
            ),
        ],
    )

    assert curve.point_count == 2
    assert curve.get_rate("10Y") == 4.25


def test_missing_tenor_raises_key_error():
    curve = YieldCurve(
        curve_id="TEST_CURVE",
        curve_date=date(2026, 8, 28),
        source=DataSource.US_TREASURY,
        points=[],
    )

    with pytest.raises(KeyError):
        curve.get_rate("10Y")