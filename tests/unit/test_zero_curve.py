"""
ZeroRateCurve interpolation. All curves here are SYNTHETIC.

Convention (ROADMAP finding P2): log discount factors are interpolated
linearly in time from an implicit node DF(0) = 1, i.e. piecewise-constant
forward rates. ``linear_zero`` is the legacy scheme, kept only to reproduce
historical results.
"""

import math
from datetime import date

import pytest
from pydantic import ValidationError

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
    ZeroRatePoint,
)


CURVE_DATE = date(2026, 9, 1)


def _curve(points, **kwargs):
    return ZeroRateCurve(
        curve_id="SYNTHETIC_TEST_CURVE",
        curve_date=CURVE_DATE,
        compounding_frequency=2,
        points=[ZeroRatePoint(time_years=t, rate=r) for t, r in points],
        **kwargs,
    )


def _df(rate, t):
    return (1.0 + rate / 2.0) ** (-2.0 * t)


def test_default_interpolation_is_log_linear_discount():
    assert _curve([(1.0, 0.05)]).interpolation == "log_linear_discount"


@pytest.mark.parametrize("t", [0.1, 0.5, 1.0, 2.7, 10.0, 30.0])
def test_flat_curve_stays_exactly_flat(t):
    curve = _curve([(0.5, 0.05), (2.0, 0.05), (30.0, 0.05)])

    assert curve.discount_factor(t) == pytest.approx(_df(0.05, t), abs=1e-14)
    assert curve.zero_rate(t) == pytest.approx(0.05, abs=1e-12)


def test_nodes_are_reproduced_exactly():
    curve = _curve([(1.0, 0.04), (2.0, 0.05)])

    assert curve.discount_factor(1.0) == pytest.approx(_df(0.04, 1.0), abs=1e-15)
    assert curve.discount_factor(2.0) == pytest.approx(_df(0.05, 2.0), abs=1e-15)


def test_midpoint_is_geometric_mean_of_node_discount_factors():
    curve = _curve([(1.0, 0.04), (2.0, 0.05)])

    expected = math.sqrt(_df(0.04, 1.0) * _df(0.05, 2.0))

    assert curve.discount_factor(1.5) == pytest.approx(expected, abs=1e-15)


def test_forward_rate_is_constant_between_nodes():
    curve = _curve([(1.0, 0.04), (2.0, 0.05)])

    def forward(t0, t1):
        return -math.log(
            curve.discount_factor(t1) / curve.discount_factor(t0)
        ) / (t1 - t0)

    assert forward(1.1, 1.3) == pytest.approx(forward(1.6, 1.9), abs=1e-12)


def test_before_first_node_interpolates_from_df_one():
    curve = _curve([(0.5, 0.04), (2.0, 0.05)])

    # Log-linear from (0, 1) to (0.5, DF1): DF(t) = DF1 ** (t / 0.5).
    assert curve.discount_factor(0.2) == pytest.approx(
        _df(0.04, 0.5) ** (0.2 / 0.5), abs=1e-15
    )


def test_zero_rate_is_consistent_with_discount_factor():
    curve = _curve([(1.0, 0.04), (2.0, 0.05)])

    for t in (0.3, 1.0, 1.4, 2.0):
        assert _df(curve.zero_rate(t), t) == pytest.approx(
            curve.discount_factor(t), abs=1e-15
        )


def test_legacy_linear_zero_interpolation():
    curve = _curve([(1.0, 0.04), (2.0, 0.05)], interpolation="linear_zero")

    assert curve.zero_rate(1.5) == pytest.approx(0.045, abs=1e-15)
    assert curve.discount_factor(1.5) == pytest.approx(
        _df(0.045, 1.5), abs=1e-15
    )
    # Flat before the first node.
    assert curve.zero_rate(0.5) == 0.04


def test_schemes_differ_between_nodes_only():
    nodes = [(1.0, 0.04), (2.0, 0.05)]
    log_linear = _curve(nodes)
    legacy = _curve(nodes, interpolation="linear_zero")

    for t in (1.0, 2.0):
        assert log_linear.discount_factor(t) == pytest.approx(
            legacy.discount_factor(t), abs=1e-15
        )

    assert abs(
        log_linear.discount_factor(1.5) - legacy.discount_factor(1.5)
    ) > 1e-6


@pytest.mark.parametrize("interpolation", ["log_linear_discount", "linear_zero"])
@pytest.mark.parametrize("t, message", [(0.0, "positive"), (-1.0, "positive"), (2.5, "horizon")])
def test_invalid_times(interpolation, t, message):
    curve = _curve([(1.0, 0.04), (2.0, 0.05)], interpolation=interpolation)

    with pytest.raises(ValueError, match=message):
        curve.discount_factor(t)

    with pytest.raises(ValueError, match=message):
        curve.zero_rate(t)


def test_unknown_interpolation_is_rejected():
    with pytest.raises(ValidationError):
        _curve([(1.0, 0.04)], interpolation="cubic")


def test_points_are_sorted_and_unique():
    curve = _curve([(2.0, 0.05), (1.0, 0.04)])

    assert [p.time_years for p in curve.points] == [1.0, 2.0]

    with pytest.raises(ValidationError, match="duplicate"):
        _curve([(1.0, 0.04), (1.0, 0.05)])
