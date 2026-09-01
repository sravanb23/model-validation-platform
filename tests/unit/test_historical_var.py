import numpy as np
import pandas as pd
import pytest

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.risk.var.historical import (
    HistoricalVaREngine,
)


def build_test_portfolio() -> Portfolio:

    return Portfolio(
        portfolio_id="PORT_VAR_TEST",
        positions=[
            Position(
                position_id="POS_A",
                instrument_id="ASSET_A",
                quantity=1,
                market_value=1_000_000.0,
            ),
            Position(
                position_id="POS_B",
                instrument_id="ASSET_B",
                quantity=1,
                market_value=500_000.0,
            ),
        ],
    )


def test_historical_var_calculation():

    np.random.seed(42)

    returns = pd.DataFrame(
        {
            "ASSET_A": np.random.normal(
                0,
                0.01,
                500,
            ),
            "ASSET_B": np.random.normal(
                0,
                0.015,
                500,
            ),
        }
    )

    engine = HistoricalVaREngine(
        min_observations=250
    )

    result = engine.calculate(
        portfolio=build_test_portfolio(),
        returns=returns,
        confidence_level=0.99,
    )

    assert result.observation_count == 500

    assert result.var > 0

    assert (
        result.expected_shortfall
        >= result.var
    )

    assert result.worst_loss > 0

    assert (
        result.worst_pnl
        <= result.best_pnl
    )


def test_missing_instrument_returns_fails():

    returns = pd.DataFrame(
        {
            "ASSET_A": [
                0.01
            ] * 100
        }
    )

    engine = HistoricalVaREngine()

    with pytest.raises(
        ValueError,
        match="Missing historical returns",
    ):

        engine.calculate(
            portfolio=(
                build_test_portfolio()
            ),
            returns=returns,
        )


def test_insufficient_history_fails():

    returns = pd.DataFrame(
        {
            "ASSET_A": [
                0.01
            ] * 10,
            "ASSET_B": [
                0.01
            ] * 10,
        }
    )

    engine = HistoricalVaREngine(
        min_observations=20
    )

    with pytest.raises(
        ValueError,
        match="Insufficient historical",
    ):

        engine.calculate(
            portfolio=(
                build_test_portfolio()
            ),
            returns=returns,
        )