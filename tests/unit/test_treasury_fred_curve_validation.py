from datetime import date
from unittest.mock import Mock

import pytest

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
    MarketDataObservation,
    MarketDataSeries,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)
from model_validation_platform.market_data.validation.treasury_fred import (
    TreasuryFredValidator,
)


TEST_DATE = date(2026, 8, 28)


TREASURY_RATES = {
    "1M": 3.85,
    "3M": 3.91,
    "6M": 3.99,
    "1Y": 4.16,
    "2Y": 4.34,
    "3Y": 4.40,
    "5Y": 4.49,
    "7Y": 4.62,
    "10Y": 4.75,
    "20Y": 5.24,
    "30Y": 5.25,
}


TENOR_MONTHS = {
    "1M": 1,
    "3M": 3,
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


def build_treasury_curve():

    return YieldCurve(
        curve_id="UST_PAR_YIELD_CURVE",
        curve_date=TEST_DATE,
        source=DataSource.US_TREASURY,
        points=[
            YieldCurvePoint(
                tenor=tenor,
                tenor_months=TENOR_MONTHS[tenor],
                rate=rate,
            )
            for tenor, rate
            in TREASURY_RATES.items()
        ],
    )


def build_fred_series(
    series_id: str,
    value: float,
):

    return MarketDataSeries(
        series_id=series_id,
        source=DataSource.FRED,
        observations=[
            MarketDataObservation(
                series_id=series_id,
                observation_date=TEST_DATE,
                value=value,
                source=DataSource.FRED,
                units="Percent",
                frequency="Daily",
            )
        ],
    )


def test_full_curve_validation_passes():

    fred_provider = Mock()
    treasury_provider = Mock()

    treasury_provider.get_curve.return_value = (
        build_treasury_curve()
    )

    validator = TreasuryFredValidator(
        fred_provider=fred_provider,
        treasury_provider=treasury_provider,
    )

    series_lookup = {
        series_id: build_fred_series(
            series_id,
            TREASURY_RATES[tenor],
        )
        for tenor, series_id
        in validator.TENOR_TO_FRED_SERIES.items()
    }

    fred_provider.get_series.side_effect = (
        lambda series_id, start_date, end_date:
            series_lookup[series_id]
    )

    result = validator.compare_curve(
        as_of_date=TEST_DATE,
        tolerance_bps=2.0,
    )

    assert result.comparison_date == TEST_DATE
    assert result.tenor_count == 11
    assert result.passed_count == 11
    assert result.failed_count == 0
    assert result.overall_passed is True

    assert result.max_difference_bps == pytest.approx(
        0.0
    )


def test_full_curve_validation_detects_failure():

    fred_provider = Mock()
    treasury_provider = Mock()

    treasury_provider.get_curve.return_value = (
        build_treasury_curve()
    )

    validator = TreasuryFredValidator(
        fred_provider=fred_provider,
        treasury_provider=treasury_provider,
    )

    series_lookup = {}

    for (
        tenor,
        series_id,
    ) in validator.TENOR_TO_FRED_SERIES.items():

        fred_value = TREASURY_RATES[tenor]

        # Deliberately create a 5 bp discrepancy
        # at the 10Y tenor.
        if tenor == "10Y":
            fred_value += 0.05

        series_lookup[series_id] = (
            build_fred_series(
                series_id,
                fred_value,
            )
        )

    fred_provider.get_series.side_effect = (
        lambda series_id, start_date, end_date:
            series_lookup[series_id]
    )

    result = validator.compare_curve(
        as_of_date=TEST_DATE,
        tolerance_bps=2.0,
    )

    assert result.tenor_count == 11
    assert result.passed_count == 10
    assert result.failed_count == 1
    assert result.overall_passed is False

    failed = [
        comparison
        for comparison in result.comparisons
        if not comparison.passed
    ]

    assert len(failed) == 1
    assert failed[0].field == "10Y"

    assert failed[0].difference_bps == pytest.approx(
        5.0
    )