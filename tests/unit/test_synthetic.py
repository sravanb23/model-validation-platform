from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from model_validation_platform.market_data.synthetic import (
    is_synthetic,
    label_synthetic,
    synthetic_banner,
    synthetic_normal_returns,
)


SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"

ASSETS = {
    "ASSET_A": (0.0001, 0.010),
    "ASSET_B": (0.0001, 0.015),
}


def test_returns_are_labelled_synthetic():
    returns = synthetic_normal_returns(
        assets=ASSETS, observations=100, seed=42
    )

    assert is_synthetic(returns) is True
    assert returns.attrs["source"].startswith("SYNTHETIC: ")
    assert "seed=42" in returns.attrs["source"]
    assert "ASSET_A(mu=0.0001, sigma=0.01)" in returns.attrs["source"]


def test_returns_match_column_by_column_draws():
    # The documented draw order: one rng, one column at a time. Scripts rely
    # on this to keep their historical output unchanged.
    rng = np.random.default_rng(42)
    expected_a = rng.normal(0.0001, 0.010, 100)
    expected_b = rng.normal(0.0001, 0.015, 100)

    returns = synthetic_normal_returns(
        assets=ASSETS, observations=100, seed=42
    )

    np.testing.assert_array_equal(returns["ASSET_A"].to_numpy(), expected_a)
    np.testing.assert_array_equal(returns["ASSET_B"].to_numpy(), expected_b)


def test_returns_are_reproducible_and_seed_dependent():
    first = synthetic_normal_returns(assets=ASSETS, observations=50, seed=1)
    second = synthetic_normal_returns(assets=ASSETS, observations=50, seed=1)
    other = synthetic_normal_returns(assets=ASSETS, observations=50, seed=2)

    pd.testing.assert_frame_equal(first, second)
    assert not first.equals(other)


def test_date_index_when_start_given():
    returns = synthetic_normal_returns(
        assets=ASSETS, observations=5, seed=42, start="2022-01-03"
    )

    assert list(returns.index) == list(
        pd.date_range("2022-01-03", periods=5, freq="B")
    )
    assert list(returns.columns) == ["ASSET_A", "ASSET_B"]


def test_unlabelled_frame_is_not_synthetic():
    assert is_synthetic(pd.DataFrame({"x": [1.0]})) is False


def test_label_requires_description():
    with pytest.raises(ValueError, match="description"):
        label_synthetic(pd.DataFrame({"x": [1.0]}), "  ")


@pytest.mark.parametrize(
    "kwargs, message",
    [
        (dict(assets={}, observations=10, seed=1), "At least one asset"),
        (dict(assets=ASSETS, observations=0, seed=1), "Observations"),
        (dict(assets={"A": (0.0, -0.1)}, observations=10, seed=1), "Volatility"),
    ],
)
def test_invalid_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        synthetic_normal_returns(**kwargs)


def test_banner_names_the_data():
    banner = synthetic_banner("made-up portfolio")

    assert "SYNTHETIC DATA: made-up portfolio" in banner
    assert "NOT derived from real market data" in banner


def test_scripts_do_not_generate_unlabelled_random_data():
    """Random data in scripts must come from the labelled helper."""

    offenders = [
        path.name
        for path in SCRIPTS_DIR.glob("*.py")
        if "default_rng" in path.read_text(encoding="utf-8")
        or "np.random" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_scripts_with_made_up_curves_print_a_banner():
    offenders = [
        path.name
        for path in SCRIPTS_DIR.glob("*.py")
        if "ZeroRatePoint(" in (text := path.read_text(encoding="utf-8"))
        and "print_synthetic_banner(" not in text
    ]

    assert offenders == []
