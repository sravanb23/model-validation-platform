"""
Independent QuantLib bond challenger.

The challenger builds its own curve from raw par quotes and its own schedule
(CLAUDE.md rule 1), so its price is a full-chain comparison with the primary
model. These tests check:

1. the challenger against closed-form known answers;
2. primary vs challenger cash flows (must match exactly);
3. price agreement for bonds whose coupons fall on curve nodes. Finding P1
   (primary time-axis mismatch) was fixed in ROADMAP task 1.0 by placing
   curve nodes on actual coupon dates;
4. the price gap that remains for bonds whose coupons fall BETWEEN nodes,
   localized to its two causes (findings P2 and P3 in ROADMAP.md). Tolerances
   are unchanged: the test asserts the validator FAILS there and that the gap
   is fully explained;
5. primary vs challenger yield and risk metrics at a COMMON price, which
   isolates the metric implementations from the curve difference.
"""

import math
from datetime import date

import pytest

from model_validation_platform.analytics_engine.curves.bootstrap import (
    ParCurveBootstrapper,
)
from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsEngine,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)
from model_validation_platform.validators.benchmarking.bond_validation import (
    BondBenchmarkValidator,
)
from model_validation_platform.validators.benchmarking.quantlib_bond import (
    QuantLibBondChallenger,
)


FLAT_DATE = date(2026, 9, 1)
FLAT_PAR = 0.0475

# Tolerance for QuantLib-vs-closed-form checks: QuantLib's iterative
# bootstrap converges discount factors to ~1e-12; on a 1,000,000 face with
# 10 flows that bounds the price error near 1e-5 dollars. 1e-4 leaves a 10x
# margin. This is a derived bound, not a tuned value.
QL_BOOTSTRAP_PRICE_TOL = 1e-4


def _bond(
    valuation_date: date,
    maturity_date: date,
    coupon_rate: float = 0.05,
) -> FixedRateBond:
    return FixedRateBond(
        instrument_id="VALIDATION_BOND",
        face_value=1_000_000.0,
        coupon_rate=coupon_rate,
        issue_date=valuation_date,
        maturity_date=maturity_date,
        coupon_frequency=2,
    )


def _closed_form_price_on_flat_par_curve(
    coupon_rate: float,
    par_rate: float,
    periods: int,
    face: float,
) -> float:
    """
    On a flat semiannual par curve, every coupon date's discount factor is
    v**k with v = 1 / (1 + par/2): sum of coupons and principal at v**k.
    """

    v = 1.0 / (1.0 + par_rate / 2.0)
    coupon = face * coupon_rate / 2.0

    return (
        sum(coupon * v**k for k in range(1, periods + 1))
        + face * v**periods
    )


# -------------------------------------------------------------------------
# 1. Known answers
# -------------------------------------------------------------------------


def test_challenger_matches_closed_form_on_flat_par_curve(
    synthetic_flat_par_curve,
):
    bond = _bond(FLAT_DATE, date(2031, 9, 1))

    result = QuantLibBondChallenger().value(
        bond=bond,
        par_curve=synthetic_flat_par_curve,
        valuation_date=FLAT_DATE,
    )

    expected = _closed_form_price_on_flat_par_curve(
        0.05, FLAT_PAR, 10, 1_000_000.0
    )

    assert result.dirty_price == pytest.approx(
        expected, abs=QL_BOOTSTRAP_PRICE_TOL
    )

    v = 1.0 / (1.0 + FLAT_PAR / 2.0)

    for k, flow in enumerate(result.cash_flows, start=1):
        assert flow.discount_factor == pytest.approx(v**k, abs=1e-12)


def test_challenger_prices_par_bond_at_par(
    synthetic_flat_par_curve,
):
    bond = _bond(
        FLAT_DATE, date(2031, 9, 1), coupon_rate=FLAT_PAR
    )

    result = QuantLibBondChallenger().value(
        bond=bond,
        par_curve=synthetic_flat_par_curve,
        valuation_date=FLAT_DATE,
    )

    assert result.dirty_price == pytest.approx(
        1_000_000.0, abs=QL_BOOTSTRAP_PRICE_TOL
    )


def test_challenger_rejects_mismatched_curve_date(
    synthetic_flat_par_curve,
):
    bond = _bond(FLAT_DATE, date(2031, 9, 1))

    with pytest.raises(ValueError, match="Curve date"):
        QuantLibBondChallenger().value(
            bond=bond,
            par_curve=synthetic_flat_par_curve,
            valuation_date=date(2026, 9, 2),
        )


# -------------------------------------------------------------------------
# 2-3. Primary vs challenger: cash flows match, price gap localized
# -------------------------------------------------------------------------


def _run_both(par_curve, valuation_date, maturity_date):
    bond = _bond(valuation_date, maturity_date)

    zero_curve = (
        ParCurveBootstrapper().bootstrap(par_curve).zero_curve
    )

    primary = BondAnalyticsEngine().analyze(
        bond=bond,
        curve=zero_curve,
        valuation_date=valuation_date,
    )

    challenger = QuantLibBondChallenger().value(
        bond=bond,
        par_curve=par_curve,
        valuation_date=valuation_date,
    )

    validation = BondBenchmarkValidator().validate(
        bond=bond,
        primary=primary,
        challenger=challenger,
    )

    return bond, zero_curve, primary, challenger, validation


def test_independent_cash_flows_match_primary(
    synthetic_flat_par_curve,
):
    *_, validation = _run_both(
        synthetic_flat_par_curve, FLAT_DATE, date(2031, 9, 1)
    )

    cash_flows = validation.cash_flow_comparison

    assert cash_flows.dates_match is True
    assert cash_flows.primary_count == 10
    assert cash_flows.challenger_count == 10
    assert cash_flows.max_amount_difference <= 0.01
    assert cash_flows.passed is True


def test_on_node_bond_agrees_on_flat_curve(
    synthetic_flat_par_curve,
):
    """
    Fixed finding P1. Every coupon of this bond falls on a curve node, so
    both models discount each flow with the factor solved for its date:
    v**k on a flat par curve, v = 1 / (1 + par/2).
    """

    bond, zero_curve, primary, challenger, validation = _run_both(
        synthetic_flat_par_curve, FLAT_DATE, date(2031, 9, 1)
    )

    v = 1.0 / (1.0 + FLAT_PAR / 2.0)

    for k, (primary_flow, challenger_flow) in enumerate(
        zip(bond.cash_flows(FLAT_DATE), challenger.cash_flows),
        start=1,
    ):
        days = (primary_flow.payment_date - FLAT_DATE).days

        assert zero_curve.discount_factor(days / 365.0) == pytest.approx(
            v**k, abs=1e-12
        )
        assert challenger_flow.discount_factor == pytest.approx(
            v**k, abs=1e-12
        )

    # Before task 1.0 the gap was $102.32. Unchanged $0.01 tolerances.
    assert abs(challenger.dirty_price - primary.dirty_price) <= 0.01
    assert validation.overall_passed is True


def test_real_curve_2026_08_31_regression(ust_par_curve_2026_08_31):
    """
    Pinned full-chain result on the real Treasury curve for 2026-08-31,
    for the README example bond (1,000,000 face, 5% semiannual, 5 years).
    Before task 1.0: primary 1,022,556.74, gap $106.46.
    """

    valuation_date = date(2026, 8, 31)

    _, _, primary, challenger, validation = _run_both(
        ust_par_curve_2026_08_31, valuation_date, date(2031, 8, 31)
    )

    assert primary.dirty_price == pytest.approx(1_022_663.20, abs=0.005)
    assert challenger.dirty_price == pytest.approx(
        1_022_663.20, abs=0.005
    )
    assert abs(challenger.dirty_price - primary.dirty_price) <= 0.01

    assert validation.cash_flow_comparison.passed is True
    assert validation.overall_passed is True


# -------------------------------------------------------------------------
# 4. Off-node bonds: remaining gap, localized (findings P2 and P3)
# -------------------------------------------------------------------------


def _log_linear_discount(nodes, time_years):
    """Log-linear discount-factor interpolation between (t, DF) nodes."""

    for (t0, d0), (t1, d1) in zip(nodes, nodes[1:]):
        if t0 <= time_years <= t1:
            weight = (time_years - t0) / (t1 - t0)

            return math.exp(
                (1.0 - weight) * math.log(d0) + weight * math.log(d1)
            )

    raise ValueError("time outside node range")


@pytest.mark.parametrize(
    "issue_date, maturity_date, expected_gap, short_end_gap",
    [
        # Before task 1.0 these gaps were -55.70 and +31.33.
        (date(2025, 3, 15), date(2030, 3, 15), -10.81, -1.20),
        (date(2021, 11, 15), date(2031, 11, 15), -55.08, -6.24),
    ],
)
def test_off_node_gap_is_interpolation_and_short_end(
    ust_par_curve_2026_08_31,
    issue_date,
    maturity_date,
    expected_gap,
    short_end_gap,
):
    """
    Seasoned bonds valued on 2026-08-31 pay on the 15th, between curve
    nodes. The node discount factors of the two models are identical (the
    curve validator checks that to 1e-8), so the whole gap comes from:

    P2, interpolation between nodes: the primary interpolates zero rates
       linearly in ACT/365 time; QuantLib's PiecewiseLogLinearDiscount
       interpolates log discount factors. Applying log-linear interpolation to
       the PRIMARY's own nodes reproduces the challenger's factor for every
       flow from 6M on.
    P3, short end: before 6M the primary uses the 1M-4M bill quotes as
       nodes, but the challenger's curve has no node before its 6M anchor.
    """

    valuation_date = date(2026, 8, 31)

    bond = FixedRateBond(
        instrument_id="VALIDATION_BOND",
        face_value=1_000_000.0,
        coupon_rate=0.05,
        issue_date=issue_date,
        maturity_date=maturity_date,
        coupon_frequency=2,
    )

    bootstrap = ParCurveBootstrapper().bootstrap(ust_par_curve_2026_08_31)

    primary = BondAnalyticsEngine().analyze(
        bond=bond,
        curve=bootstrap.zero_curve,
        valuation_date=valuation_date,
    )

    challenger = QuantLibBondChallenger().value(
        bond=bond,
        par_curve=ust_par_curve_2026_08_31,
        valuation_date=valuation_date,
    )

    nodes = [(0.0, 1.0)] + [
        (point.time_years, point.discount_factor)
        for point in bootstrap.points
    ]

    unexplained_short_end = 0.0

    for primary_flow, challenger_flow in zip(
        bond.cash_flows(valuation_date), challenger.cash_flows
    ):
        t = (primary_flow.payment_date - valuation_date).days / 365.0
        log_linear = _log_linear_discount(nodes, t)

        if t >= 0.5:
            # P2: interpolation method is the entire difference.
            assert challenger_flow.discount_factor == pytest.approx(
                log_linear, abs=1e-12
            )
        else:
            # P3: the only flows log-linear cannot explain are before 6M.
            unexplained_short_end += primary_flow.total_amount * (
                challenger_flow.discount_factor - log_linear
            )

    gap = challenger.dirty_price - primary.dirty_price

    assert gap == pytest.approx(expected_gap, abs=0.005)
    assert unexplained_short_end == pytest.approx(short_end_gap, abs=0.005)

    validation = BondBenchmarkValidator().validate(
        bond=bond, primary=primary, challenger=challenger
    )
    assert validation.cash_flow_comparison.passed is True
    assert validation.price_comparison.passed is False


# -------------------------------------------------------------------------
# 5. Yield and risk metric implementations at a common price
# -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "fixture_name, valuation_date, maturity_date",
    [
        ("synthetic_flat_par_curve", FLAT_DATE, date(2031, 9, 1)),
        ("ust_par_curve_2026_08_31", date(2026, 8, 31), date(2031, 8, 31)),
    ],
)
def test_yield_metrics_agree_at_common_price(
    request, fixture_name, valuation_date, maturity_date
):
    par_curve = request.getfixturevalue(fixture_name)

    bond = _bond(valuation_date, maturity_date)

    challenger = QuantLibBondChallenger().value(
        bond=bond,
        par_curve=par_curve,
        valuation_date=valuation_date,
    )

    engine = BondAnalyticsEngine()

    primary_yield = engine.yield_to_maturity(
        bond=bond,
        valuation_date=valuation_date,
        market_price=challenger.dirty_price,
    )

    (
        macaulay,
        modified,
        convexity,
        dv01,
    ) = engine.risk_metrics(
        bond=bond,
        valuation_date=valuation_date,
        market_price=challenger.dirty_price,
        yield_to_maturity=primary_yield,
    )

    # Same tolerances as BondBenchmarkValidator defaults.
    assert primary_yield == pytest.approx(
        challenger.yield_to_maturity, abs=1e-8
    )
    assert macaulay == pytest.approx(
        challenger.macaulay_duration, abs=1e-6
    )
    assert modified == pytest.approx(
        challenger.modified_duration, abs=1e-6
    )
    assert convexity == pytest.approx(challenger.convexity, abs=1e-5)
    assert dv01 == pytest.approx(challenger.dv01, abs=0.01)
