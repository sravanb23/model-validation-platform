from datetime import date

import pytest
from pydantic import ValidationError

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
    MarketDataObservation,
    MarketDataSeries,
)


def test_market_data_observation_creation():
    observation = MarketDataObservation(
        series_id="DGS10",
        observation_date=date(2026, 8, 28),
        value=4.25,
        source=DataSource.FRED,
        units="Percent",
        frequency="Daily",
    )

    assert observation.series_id == "DGS10"
    assert observation.value == 4.25
    assert observation.source == DataSource.FRED


def test_market_data_rejects_nan():
    with pytest.raises(ValidationError):
        MarketDataObservation(
            series_id="DGS10",
            observation_date=date(2026, 8, 28),
            value=float("nan"),
            source=DataSource.FRED,
        )


def test_market_data_series_count():
    series = MarketDataSeries(
        series_id="DGS10",
        source=DataSource.FRED,
        observations=[
            MarketDataObservation(
                series_id="DGS10",
                observation_date=date(2026, 8, 27),
                value=4.20,
                source=DataSource.FRED,
            ),
            MarketDataObservation(
                series_id="DGS10",
                observation_date=date(2026, 8, 28),
                value=4.25,
                source=DataSource.FRED,
            ),
        ],
    )

    assert series.observation_count == 2