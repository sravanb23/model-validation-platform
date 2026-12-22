import numpy as np
import pandas as pd
import pytest

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.risk.var.monte_carlo import (
    MonteCarloVaREngine,
)


def build_portfolio() -> Portfolio:

    return Portfolio(
        portfolio_id="PORT_MC_TEST",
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


def build_returns() -> pd.DataFrame:

    rng = np.random.default_rng(
        42
    )

    return pd.DataFrame(
        {
            "ASSET_A": rng.normal(
                0.0001,
                0.01,
                1000,
            ),
            "ASSET_B": rng.normal(
                0.0002,
                0.015,
                1000,
            ),
        }
    )


def test_monte_carlo_var():

    engine = MonteCarloVaREngine(
        min_observations=250
    )

    result = engine.calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        confidence_level=0.99,
        simulation_count=50_000,
        random_seed=123,
    )

    assert result.var > 0

    assert (
        result.expected_shortfall
        >= result.var
    )

    assert (
        result.simulated_pnl_volatility
        > 0
    )

    assert (
        result.simulation_count
        == 50_000
    )


def test_monte_carlo_is_reproducible():

    engine = MonteCarloVaREngine()

    first = engine.calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        simulation_count=20_000,
        random_seed=12345,
    )

    second = engine.calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        simulation_count=20_000,
        random_seed=12345,
    )

    assert first.var == pytest.approx(
        second.var
    )

    assert (
        first.expected_shortfall
        == pytest.approx(
            second.expected_shortfall
        )
    )


def test_longer_horizon_increases_var():

    engine = MonteCarloVaREngine()

    one_day = engine.calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        horizon_days=1,
        simulation_count=50_000,
        random_seed=42,
    )

    ten_day = engine.calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        horizon_days=10,
        simulation_count=50_000,
        random_seed=42,
    )

    assert ten_day.var > one_day.var


def test_missing_returns_fails():

    returns = pd.DataFrame(
        {
            "ASSET_A": [
                0.01
            ] * 100
        }
    )

    with pytest.raises(
        ValueError,
        match="Missing historical returns",
    ):

        MonteCarloVaREngine().calculate(
            portfolio=build_portfolio(),
            returns=returns,
        )

def test_default_run_uses_100k_simulations():
    """Backs the README's 100,000 scenarios per run (engine default)."""

    result = MonteCarloVaREngine().calculate(
        portfolio=build_portfolio(),
        returns=build_returns(),
        confidence_level=0.99,
        random_seed=7,
    )

    assert result.simulation_count == 100_000
    assert result.expected_shortfall >= result.var > 0
