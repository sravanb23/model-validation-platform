import pytest

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)


def test_position_direction():

    long_position = Position(
        position_id="POS_LONG",
        instrument_id="BOND_5Y",
        quantity=10,
        market_price=102.5,
        market_value=1_025_000.0,
    )

    short_position = Position(
        position_id="POS_SHORT",
        instrument_id="BOND_10Y",
        quantity=-5,
        market_price=98.0,
        market_value=-490_000.0,
    )

    assert long_position.is_long is True
    assert long_position.is_short is False

    assert short_position.is_long is False
    assert short_position.is_short is True


def test_portfolio_aggregation():

    portfolio = Portfolio(
        portfolio_id="PORT_001",
        name="Model Validation Test Portfolio",
        positions=[
            Position(
                position_id="POS_001",
                instrument_id="BOND_5Y",
                quantity=10,
                market_value=1_000_000.0,
            ),
            Position(
                position_id="POS_002",
                instrument_id="BOND_10Y",
                quantity=-5,
                market_value=-400_000.0,
            ),
        ],
    )

    assert portfolio.position_count == 2

    assert portfolio.market_value == pytest.approx(
        600_000.0
    )

    assert portfolio.gross_exposure == pytest.approx(
        1_400_000.0
    )

    assert portfolio.net_exposure == pytest.approx(
        600_000.0
    )


def test_get_position():

    portfolio = Portfolio(
        portfolio_id="PORT_001",
        positions=[
            Position(
                position_id="POS_001",
                instrument_id="BOND_5Y",
                quantity=10,
                market_value=1_000_000.0,
            )
        ],
    )

    position = portfolio.get_position(
        "POS_001"
    )

    assert position.instrument_id == "BOND_5Y"


def test_get_missing_position_raises():

    portfolio = Portfolio(
        portfolio_id="PORT_001"
    )

    with pytest.raises(KeyError):
        portfolio.get_position(
            "DOES_NOT_EXIST"
        )