from datetime import date
from unittest.mock import Mock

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


def test_treasury_fred_tenor_comparison():

    treasury_provider = Mock()

    treasury_provider.get_curve.return_value = YieldCurve(
        curve_id="UST_PAR_YIELD_CURVE",
        curve_date=date(2026, 8, 31),
        source=DataSource.US_TREASURY,
        points=[
            YieldCurvePoint(
                tenor="10Y",
                tenor_months=120,
                rate=4.75,
            )
        ],
    )

    fred_provider = Mock()

    fred_provider.get_series.return_value = MarketDataSeries(
        series_id="DGS10",
        source=DataSource.FRED,
        observations=[
            MarketDataObservation(
                series_id="DGS10",
                observation_date=date(2026, 8, 31),
                value=4.74,
                source=DataSource.FRED,
                units="Percent",
                frequency="Daily",
            )
        ],
    )

    validator = TreasuryFredValidator(
        fred_provider=fred_provider,
        treasury_provider=treasury_provider,
    )

    result = validator.compare_tenor(
        tenor="10Y",
        as_of_date=date(2026, 8, 31),
        tolerance_bps=2.0,
    )

    assert result.field == "10Y"
    assert round(result.difference_bps, 6) == 1.0
    assert result.passed is True

    fred_provider.get_series.assert_called_once_with(
        series_id="DGS10",
        start_date=date(2026, 8, 21),
        end_date=date(2026, 8, 31),
    )