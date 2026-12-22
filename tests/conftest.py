from datetime import date

import pytest

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)


# REAL (not synthetic) data: U.S. Treasury Daily Par Yield Curve Rates for
# 2026-08-31, percent, as published at home.treasury.gov
# (daily_treasury_yield_curve XML feed, field BC_*). Fetched 2026-12-22.
# Inlined so tests never touch the network.
UST_PAR_2026_08_31 = [
    ("1M", 1, 3.85),
    ("2M", 2, 3.88),
    ("3M", 3, 3.91),
    ("4M", 4, 3.96),
    ("6M", 6, 3.99),
    ("1Y", 12, 4.16),
    ("2Y", 24, 4.34),
    ("3Y", 36, 4.40),
    ("5Y", 60, 4.49),
    ("7Y", 84, 4.62),
    ("10Y", 120, 4.75),
    ("20Y", 240, 5.24),
    ("30Y", 360, 5.25),
]


def make_par_curve(
    curve_date: date,
    tenors: list[tuple[str, int, float]],
    curve_id: str,
    source: DataSource,
) -> YieldCurve:
    return YieldCurve(
        curve_id=curve_id,
        curve_date=curve_date,
        source=source,
        points=[
            YieldCurvePoint(
                tenor=tenor,
                tenor_months=months,
                rate=rate,
                units="Percent",
            )
            for tenor, months, rate in tenors
        ],
    )


@pytest.fixture
def ust_par_curve_2026_08_31() -> YieldCurve:
    """Real Treasury par curve for 2026-08-31 (see source note above)."""

    return make_par_curve(
        date(2026, 8, 31),
        UST_PAR_2026_08_31,
        "UST_PAR_YIELD_CURVE",
        DataSource.US_TREASURY,
    )


@pytest.fixture
def synthetic_flat_par_curve() -> YieldCurve:
    """SYNTHETIC: flat 4.75% par curve on 2026-09-01, all 13 Treasury tenors."""

    return make_par_curve(
        date(2026, 9, 1),
        [(tenor, months, 4.75) for tenor, months, _ in UST_PAR_2026_08_31],
        "SYNTHETIC_FLAT_4.75_PAR",
        DataSource.SYNTHETIC,
    )
