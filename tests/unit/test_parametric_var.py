import numpy as np
import pandas as pd
import pytest

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.risk.var.parametric import (
    ParametricVaREngine,
)


def build_portfolio() -> Portfolio:

    return Portfolio(
        portfolio_id="PORT_PARAMETRIC",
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


def test_parametric_var_calculation():

    rng = np.random.default_rng(
        42
    )

    returns = pd.DataFrame(
        {
            "ASSET_A": rng.normal(
                0,
                0.01,
                1000,
            ),
            "ASSET_B": rng.normal(
                0,
                0.015,
                1000,
            ),
        }
    )

    engine = ParametricVaREngine(
        min_observations=250
    )

    result = engine.calculate(
        portfolio=build_portfolio(),
        returns=returns,
        confidence_level=0.99,
    )

    assert result.var > 0

    assert (
        result.expected_shortfall
        > result.var
    )

    assert (
        result.portfolio_volatility
        > 0
    )

    assert len(
        result.components
    ) == 2


def test_component_var_sums_to_total_var():

    rng = np.random.default_rng(
        123
    )

    returns = pd.DataFrame(
        {
            "ASSET_A": rng.normal(
                0.0001,
                0.01,
                1000,
            ),
            "ASSET_B": rng.normal(
                0.0002,
                0.02,
                1000,
            ),
        }
    )

    result = (
        ParametricVaREngine()
        .calculate(
            portfolio=build_portfolio(),
            returns=returns,
            confidence_level=0.99,
        )
    )

    component_total = sum(
        component.component_var
        for component
        in result.components
    )

    assert component_total == pytest.approx(
        result.var,
        rel=1e-10,
    )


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

        ParametricVaREngine().calculate(
            portfolio=build_portfolio(),
            returns=returns,
        )