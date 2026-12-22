"""
Rolling VaR / ES forecaster (task 1.1, with 1.2's ES series).

All return series here are SYNTHETIC: either labelled i.i.d. normal draws
from ``synthetic_normal_returns`` or small hand-built windows whose VaR and
ES are known in closed form.
"""

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.market_data.synthetic import (
    label_synthetic,
    synthetic_normal_returns,
)
from model_validation_platform.risk.var.monte_carlo import (
    MonteCarloVaREngine,
)
from model_validation_platform.risk.var.rolling import (
    DEFAULT_CONFIDENCE_LEVELS,
    DEFAULT_SIMULATION_COUNT,
    DEFAULT_WINDOW,
    VAR_METHODS,
    RollingVaRForecaster,
    per_date_seed,
)
from model_validation_platform.validators.backtesting.var_backtest import (
    VaRBacktester,
)


# Small Monte Carlo sample for speed. Tests that compare Monte Carlo runs
# compare runs with identical seeds, so the sample size sets no tolerance.
FAST_SIMULATIONS = 2_000


def _portfolio():
    return Portfolio(
        portfolio_id="PORT_SYNTHETIC",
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
                market_value=750_000.0,
            ),
        ],
    )


def _single_asset_portfolio(market_value=1_000_000.0):
    return Portfolio(
        portfolio_id="PORT_SINGLE",
        positions=[
            Position(
                position_id="POS_X",
                instrument_id="X",
                quantity=1,
                market_value=market_value,
            )
        ],
    )


def _returns(observations=300, seed=7):
    return synthetic_normal_returns(
        assets={
            "ASSET_A": (0.0001, 0.01),
            "ASSET_B": (0.0001, 0.015),
        },
        observations=observations,
        seed=seed,
        start="2024-01-02",
    )


def _forecaster(**kwargs):
    kwargs.setdefault("simulation_count", FAST_SIMULATIONS)
    return RollingVaRForecaster(**kwargs)


def _single_column(values, start="2024-01-02"):
    index = pd.date_range(start, periods=len(values), freq="B")
    frame = pd.DataFrame({"X": values}, index=index)
    return label_synthetic(frame, "hand-built single-asset returns")


# ---------------------------------------------------------------------------
# Defaults (task 1.1 decisions)
# ---------------------------------------------------------------------------


def test_defaults_match_the_recorded_decisions():
    forecaster = RollingVaRForecaster()

    assert DEFAULT_WINDOW == 250
    assert forecaster.window == 250
    assert forecaster.confidence_levels == (0.99, 0.975)
    assert DEFAULT_CONFIDENCE_LEVELS == (0.99, 0.975)
    assert forecaster.simulation_count == 100_000
    assert DEFAULT_SIMULATION_COUNT == 100_000


def test_monte_carlo_runs_with_the_100k_default():
    # 252 rows -> 2 forecast dates, so 100K draws stay cheap.
    run = RollingVaRForecaster().run(
        portfolio=_portfolio(),
        returns=_returns(observations=252),
        method="monte_carlo",
    )

    for result in run.results:
        assert result.simulation_count == 100_000
        assert len(result.forecasts) == 2


# ---------------------------------------------------------------------------
# Window and no look-ahead
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", VAR_METHODS)
def test_each_forecast_uses_exactly_the_window_rows_before_its_date(method):
    returns = _returns(observations=270)
    dates = returns.index

    run = _forecaster().run(
        portfolio=_portfolio(), returns=returns, method=method
    )

    for result in run.results:
        assert len(result.forecasts) == 270 - 250
        assert result.usable_rows == 270
        assert result.dropped_rows == 0

        # The first forecast is on the 251st row.
        assert result.forecasts[0].forecast_date == dates[250]

        for offset, forecast in enumerate(result.forecasts):
            position = 250 + offset

            assert forecast.forecast_date == dates[position]
            assert forecast.window_start == dates[position - 250]
            assert forecast.window_end == dates[position - 1]
            assert forecast.observation_count == 250


@pytest.mark.parametrize("method", VAR_METHODS)
def test_a_shock_on_day_t_does_not_change_the_forecast_for_day_t(method):
    returns = _returns(observations=280)
    shocked = returns.copy()

    shock_position = 265
    shocked.iloc[shock_position] = [-0.40, -0.40]

    forecaster = _forecaster()

    base = forecaster.run(
        portfolio=_portfolio(), returns=returns, method=method
    )
    hit = forecaster.run(
        portfolio=_portfolio(), returns=shocked, method=method
    )

    t = shock_position - 250  # index of day t in the forecast list

    for level in DEFAULT_CONFIDENCE_LEVELS:
        before = base.at(level).forecasts
        after = hit.at(level).forecasts

        # Every forecast up to and including day t is unchanged.
        for i in range(t + 1):
            assert after[i].var == before[i].var
            assert after[i].expected_shortfall == before[i].expected_shortfall

        # The realized P&L on day t is the shock: -0.40 x 1,750,000.
        assert after[t].realized_pnl == pytest.approx(-700_000.0, rel=1e-12)
        assert before[t].realized_pnl != after[t].realized_pnl

        # The day after, the shock is in the window and the forecast moves.
        assert after[t + 1].var > before[t + 1].var


# ---------------------------------------------------------------------------
# Known answers
# ---------------------------------------------------------------------------


def test_historical_var_and_es_known_answer():
    """
    Window of 250 returns -k/1000 (k = 1..250, shuffled), $1m position:
    losses are k x 1,000. numpy's "higher" quantile picks sorted index
    ceil(249 q):
      99%:   index 247 -> loss 248,000; ES = mean(248..250) = 249,000
      97.5%: index 243 -> loss 244,000; ES = mean(244..250) = 247,000
    """

    k = np.random.default_rng(3).permutation(np.arange(1, 251))
    values = list(-k / 1000.0) + [0.0]  # forecast day has a zero return

    run = _forecaster().run(
        portfolio=_single_asset_portfolio(),
        returns=_single_column(values),
        method="historical",
    )

    at_99 = run.at(0.99).forecasts[0]
    at_975 = run.at(0.975).forecasts[0]

    assert at_99.var == pytest.approx(248_000.0, rel=1e-12)
    assert at_99.expected_shortfall == pytest.approx(249_000.0, rel=1e-12)
    assert at_975.var == pytest.approx(244_000.0, rel=1e-12)
    assert at_975.expected_shortfall == pytest.approx(247_000.0, rel=1e-12)
    assert at_99.realized_pnl == 0.0


def test_parametric_var_and_es_known_answer():
    """
    Window alternating +1% / -1% (125 each): mean 0, sample variance
    250 a^2 / 249. With a $1m position, sigma_P&L = 10,000 sqrt(250/249).
    VaR = z sigma;  ES = sigma phi(z) / (1 - q).
    """

    values = [0.01, -0.01] * 125 + [0.0]

    run = _forecaster().run(
        portfolio=_single_asset_portfolio(),
        returns=_single_column(values),
        method="parametric",
    )

    sigma = 10_000.0 * np.sqrt(250.0 / 249.0)

    for level in (0.99, 0.975):
        z = norm.ppf(level)
        forecast = run.at(level).forecasts[0]

        assert forecast.var == pytest.approx(z * sigma, rel=1e-12)
        assert forecast.expected_shortfall == pytest.approx(
            sigma * norm.pdf(z) / (1.0 - level), rel=1e-12
        )


def test_realized_pnl_uses_fixed_position_values_summed_by_instrument():
    portfolio = Portfolio(
        portfolio_id="PORT_SPLIT",
        positions=[
            Position(position_id="P1", instrument_id="X",
                     quantity=1, market_value=600_000.0),
            Position(position_id="P2", instrument_id="X",
                     quantity=1, market_value=400_000.0),
        ],
    )

    values = [0.01, -0.01] * 125 + [-0.02, 0.03]

    result = _forecaster().run(
        portfolio=portfolio,
        returns=_single_column(values),
        method="historical",
    ).at(0.99)

    pnl = [forecast.realized_pnl for forecast in result.forecasts]

    assert pnl == pytest.approx([-20_000.0, 30_000.0], rel=1e-12)


def test_reproduces_the_historical_backtest_script():
    """
    Same SYNTHETIC data and portfolio as scripts/backtest_historical_var.py
    before it moved onto the library: 750 forecasts, 10 exceptions,
    Kupiec LR 0.762068, Christoffersen LR 0.270644, both pass.
    """

    returns = synthetic_normal_returns(
        assets={
            "ASSET_A": (0.0001, 0.01),
            "ASSET_B": (0.0001, 0.015),
        },
        observations=1000,
        seed=42,
        start="2022-01-03",
    )

    result = RollingVaRForecaster(confidence_levels=(0.99,)).run(
        portfolio=_portfolio(), returns=returns, method="historical"
    ).at(0.99)

    backtest = VaRBacktester().run(
        model_name="Historical VaR",
        realized_pnl=result.realized_pnl_series(),
        var_forecasts=result.var_series(),
        confidence_level=0.99,
    )

    assert backtest.exceptions.observation_count == 750
    assert backtest.exceptions.actual_exception_count == 10
    assert backtest.kupiec.likelihood_ratio == pytest.approx(0.762068, abs=5e-7)
    assert backtest.christoffersen.likelihood_ratio == pytest.approx(
        0.270644, abs=5e-7
    )
    assert backtest.overall_passed


def test_exception_counts_behind_the_readme_table():
    """Historical and parametric counts on the script's SYNTHETIC data at
    both levels (README table). Monte Carlo comes from the script."""

    returns = synthetic_normal_returns(
        assets={
            "ASSET_A": (0.0001, 0.01),
            "ASSET_B": (0.0001, 0.015),
        },
        observations=1000,
        seed=42,
        start="2022-01-03",
    )

    expected = {
        ("historical", 0.99): 10,
        ("historical", 0.975): 20,
        ("parametric", 0.99): 13,
        ("parametric", 0.975): 23,
    }

    for method in ("historical", "parametric"):
        run = RollingVaRForecaster().run(
            portfolio=_portfolio(), returns=returns, method=method
        )

        for level in (0.99, 0.975):
            result = run.at(level)
            backtest = VaRBacktester().run(
                model_name=method,
                realized_pnl=result.realized_pnl_series(),
                var_forecasts=result.var_series(),
                confidence_level=level,
            )

            assert backtest.exceptions.observation_count == 750
            assert (
                backtest.exceptions.actual_exception_count
                == expected[(method, level)]
            )


# ---------------------------------------------------------------------------
# Task 1.2: ES alongside VaR
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", VAR_METHODS)
def test_es_is_at_least_var_on_every_date(method):
    run = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(observations=320),
        method=method,
    )

    for result in run.results:
        assert len(result.forecasts) == 70

        for forecast in result.forecasts:
            assert forecast.expected_shortfall >= forecast.var

        es = result.expected_shortfall_series()
        var = result.var_series()
        assert es.index.equals(var.index)
        assert (es >= var).all()


@pytest.mark.parametrize("method", VAR_METHODS)
def test_99_percent_var_is_at_least_97_5_percent_var(method):
    run = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method=method
    )

    high = run.at(0.99).var_series()
    low = run.at(0.975).var_series()

    assert (high >= low).all()


# ---------------------------------------------------------------------------
# Monte Carlo reproducibility
# ---------------------------------------------------------------------------


def test_monte_carlo_run_is_reproducible():
    first = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="monte_carlo"
    )
    second = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="monte_carlo"
    )

    assert first == second


def test_a_single_date_can_be_rerun_from_its_stored_seed():
    returns = _returns()

    result = _forecaster(base_seed=11).run(
        portfolio=_portfolio(), returns=returns, method="monte_carlo"
    ).at(0.99)

    forecast = result.forecasts[17]
    position = 250 + 17

    assert forecast.random_seed == per_date_seed(11, forecast.forecast_date)

    direct = MonteCarloVaREngine().calculate(
        portfolio=_portfolio(),
        returns=returns.iloc[position - 250:position],
        confidence_level=0.99,
        simulation_count=FAST_SIMULATIONS,
        random_seed=forecast.random_seed,
    )

    assert direct.var == forecast.var
    assert direct.expected_shortfall == forecast.expected_shortfall


def test_seed_depends_on_the_date_not_on_where_the_history_starts():
    returns = _returns(observations=300)
    trimmed = returns.iloc[10:]

    full = _forecaster().run(
        portfolio=_portfolio(), returns=returns, method="monte_carlo"
    ).at(0.99)
    later = _forecaster().run(
        portfolio=_portfolio(), returns=trimmed, method="monte_carlo"
    ).at(0.99)

    full_by_date = {f.forecast_date: f for f in full.forecasts}

    assert len(later.forecasts) == 40

    for forecast in later.forecasts:
        match = full_by_date[forecast.forecast_date]
        assert forecast.window_start == match.window_start
        assert forecast.random_seed == match.random_seed
        assert forecast.var == match.var


def test_both_levels_share_the_seed_of_their_date():
    run = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="monte_carlo"
    )

    seeds_99 = [f.random_seed for f in run.at(0.99).forecasts]
    seeds_975 = [f.random_seed for f in run.at(0.975).forecasts]

    assert seeds_99 == seeds_975
    assert len(set(seeds_99)) == len(seeds_99)


def test_a_different_base_seed_changes_monte_carlo_forecasts():
    a = _forecaster(base_seed=1).run(
        portfolio=_portfolio(), returns=_returns(), method="monte_carlo"
    ).at(0.99)
    b = _forecaster(base_seed=2).run(
        portfolio=_portfolio(), returns=_returns(), method="monte_carlo"
    ).at(0.99)

    assert a.var_series().ne(b.var_series()).any()


def test_per_date_seed():
    day = pd.Timestamp("2025-06-30")

    assert per_date_seed(5, day) == per_date_seed(5, day)
    assert per_date_seed(5, day) != per_date_seed(5, day + pd.Timedelta(days=1))
    assert per_date_seed(5, day) != per_date_seed(6, day)

    with pytest.raises(ValueError, match="non-negative"):
        per_date_seed(-1, day)


def test_non_monte_carlo_results_carry_no_seed():
    result = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="parametric"
    ).at(0.99)

    assert result.simulation_count is None
    assert result.base_seed is None
    assert all(f.random_seed is None for f in result.forecasts)


# ---------------------------------------------------------------------------
# Missing data
# ---------------------------------------------------------------------------


def test_unusable_rows_are_skipped_and_windows_count_usable_rows():
    returns = _returns(observations=260)
    returns.iloc[100, 0] = np.nan      # inside every early window
    returns.iloc[255, 1] = np.inf      # would be a forecast date

    result = _forecaster().run(
        portfolio=_portfolio(), returns=returns, method="historical"
    ).at(0.99)

    usable_dates = returns.index.delete([100, 255])

    assert result.total_rows == 260
    assert result.usable_rows == 258
    assert result.dropped_rows == 2
    assert len(result.forecasts) == 8

    forecast_dates = [f.forecast_date for f in result.forecasts]
    assert returns.index[100] not in forecast_dates
    assert returns.index[255] not in forecast_dates

    first = result.forecasts[0]
    assert first.forecast_date == usable_dates[250]
    assert first.window_start == usable_dates[0]
    assert first.window_end == usable_dates[249]
    assert first.observation_count == 250


def test_missing_values_in_other_columns_are_ignored():
    returns = _returns(observations=260)
    returns["UNUSED"] = np.nan

    result = _forecaster().run(
        portfolio=_portfolio(), returns=returns, method="historical"
    ).at(0.99)

    assert result.usable_rows == 260
    assert len(result.forecasts) == 10


def test_too_few_usable_rows_fails_with_the_counts():
    returns = _returns(observations=260)
    returns.iloc[10:20, 0] = np.nan

    with pytest.raises(
        ValueError,
        match=(
            r"need at least 251 \(a 250-row window plus one forecast "
            r"date\), got 250 usable of 260 rows \(10 dropped"
        ),
    ):
        _forecaster().run(
            portfolio=_portfolio(), returns=returns, method="historical"
        )


def test_exactly_window_plus_one_usable_rows_gives_one_forecast():
    result = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(observations=251),
        method="parametric",
    ).at(0.975)

    assert len(result.forecasts) == 1


# ---------------------------------------------------------------------------
# Labels and errors
# ---------------------------------------------------------------------------


def test_synthetic_label_is_carried_to_the_result():
    result = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="historical"
    ).at(0.99)

    assert result.synthetic is True
    assert result.source.startswith("SYNTHETIC")


def test_unlabelled_returns_are_not_marked_synthetic():
    returns = _returns()
    returns.attrs.clear()

    result = _forecaster().run(
        portfolio=_portfolio(), returns=returns, method="historical"
    ).at(0.99)

    assert result.synthetic is False
    assert result.source is None


def test_unknown_confidence_level_lookup():
    run = _forecaster().run(
        portfolio=_portfolio(), returns=_returns(), method="historical"
    )

    with pytest.raises(KeyError, match="0.95"):
        run.at(0.95)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"window": 1}, "at least 2"),
        ({"window": 2.5}, "integer"),
        ({"window": True}, "integer"),
        ({"confidence_levels": ()}, "At least one"),
        ({"confidence_levels": (0.99, 1.0)}, "between 0 and 1"),
        ({"confidence_levels": (0.0,)}, "between 0 and 1"),
        ({"confidence_levels": (0.99, 0.99)}, "unique"),
        ({"simulation_count": 0}, "Simulation count"),
        ({"base_seed": -1}, "non-negative"),
    ],
)
def test_invalid_settings(kwargs, message):
    with pytest.raises(ValueError, match=message):
        RollingVaRForecaster(**kwargs)


def test_unknown_method():
    with pytest.raises(ValueError, match="Unknown VaR method 'garch'"):
        _forecaster().run(
            portfolio=_portfolio(), returns=_returns(), method="garch"
        )


def test_empty_portfolio():
    with pytest.raises(ValueError, match="no positions"):
        _forecaster().run(
            portfolio=Portfolio(portfolio_id="EMPTY"),
            returns=_returns(),
            method="historical",
        )


def test_missing_instrument_returns():
    returns = _returns().drop(columns=["ASSET_B"])

    with pytest.raises(ValueError, match="Missing historical returns for: ASSET_B"):
        _forecaster().run(
            portfolio=_portfolio(), returns=returns, method="historical"
        )


def test_returns_need_a_datetime_index():
    returns = _returns().reset_index(drop=True)

    with pytest.raises(ValueError, match="DatetimeIndex"):
        _forecaster().run(
            portfolio=_portfolio(), returns=returns, method="historical"
        )


def test_duplicate_dates_are_rejected():
    returns = _returns()
    returns.index = returns.index.where(
        np.arange(len(returns)) != 5, returns.index[4]
    )

    with pytest.raises(ValueError, match="duplicate"):
        _forecaster().run(
            portfolio=_portfolio(), returns=returns, method="historical"
        )


def test_unsorted_dates_are_rejected():
    returns = _returns().iloc[::-1]

    with pytest.raises(ValueError, match="sorted ascending"):
        _forecaster().run(
            portfolio=_portfolio(), returns=returns, method="historical"
        )
