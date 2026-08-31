from datetime import date

from model_validation_platform.market_data.schemas.market_data import MarketDataPoint


def test_market_data_point_creation():
    point = MarketDataPoint(
        symbol="SPY",
        value=650.25,
        observation_date=date(2026, 8, 31),
        source="test",
    )

    assert point.symbol == "SPY"
    assert point.value == 650.25
    assert point.source == "test"