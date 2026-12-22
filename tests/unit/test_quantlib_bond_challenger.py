"""
Independent QuantLib bond challenger.

The challenger builds its own curve from raw par quotes and its own schedule
(CLAUDE.md rule 1), so its price is a full-chain comparison with the primary
model. These tests check:

1. the challenger against closed-form known answers;
2. primary vs challenger cash flows (must match exactly);
3. the remaining price difference, localized to its root cause (an open
   finding in the PRIMARY model, see ROADMAP.md finding P1). Tolerances are
   unchanged; the test asserts the validator FAILS on price and that the gap
   is entirely explained;
4. primary vs challenger yield and risk metrics at a COMMON price, which
   isolates the metric implementations from the curve difference.
"""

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


def test_price_gap_is_primary_time_axis_mismatch(
    synthetic_flat_par_curve,
):
    """
    Finding P1 (primary model). The primary bootstrapper solves node k on a
    nominal grid t = k/2 years, but the primary pricer reads the curve at
    t = days/365. On a flat par curve the correct coupon-date discount
    factor is v**k; the primary uses v**(2*days/365). The two agree only
    where days/365 == k/2 exactly (here 2027-09-01, 365 days).
    """

    bond, zero_curve, primary, challenger, validation = _run_both(
        synthetic_flat_par_curve, FLAT_DATE, date(2031, 9, 1)
    )

    v = 1.0 / (1.0 + FLAT_PAR / 2.0)

    explained_gap = 0.0

    for k, (primary_flow, challenger_flow) in enumerate(
        zip(bond.cash_flows(FLAT_DATE), challenger.cash_flows),
        start=1,
    ):
        days = (primary_flow.payment_date - FLAT_DATE).days

        primary_df = zero_curve.discount_factor(days / 365.0)

        # Root cause, flow by flow.
        assert primary_df == pytest.approx(
            v ** (2.0 * days / 365.0), abs=1e-12
        )
        assert challenger_flow.discount_factor == pytest.approx(
            v**k, abs=1e-12
        )

        explained_gap += primary_flow.total_amount * (
            challenger_flow.discount_factor - primary_df
        )

    # Day 365 is the only on-grid date: discount factors agree there.
    one_year = challenger.cash_flows[1]
    assert one_year.payment_date == date(2027, 9, 1)
    assert one_year.discount_factor == pytest.approx(
        zero_curve.discount_factor(1.0), abs=1e-12
    )

    actual_gap = challenger.dirty_price - primary.dirty_price

    # The whole gap is the discount-factor difference: nothing left over
    # from cash flows or the pricing engines.
    assert actual_gap == pytest.approx(explained_gap, abs=1e-6)
    assert actual_gap == pytest.approx(102.32, abs=0.005)

    # Unchanged $0.01 tolerance: the validator must report the finding.
    assert validation.price_comparison.passed is False
    assert validation.overall_passed is False


def test_real_curve_2026_08_31_regression(ust_par_curve_2026_08_31):
    """
    Pinned full-chain result on the real Treasury curve for 2026-08-31,
    the README's example bond (1,000,000 face, 5% semiannual, 5 years).
    """

    valuation_date = date(2026, 8, 31)

    _, _, primary, challenger, validation = _run_both(
        ust_par_curve_2026_08_31, valuation_date, date(2031, 8, 31)
    )

    assert primary.dirty_price == pytest.approx(1_022_556.74, abs=0.005)
    assert challenger.dirty_price == pytest.approx(
        1_022_663.20, abs=0.005
    )
    assert (
        challenger.dirty_price - primary.dirty_price
    ) == pytest.approx(106.46, abs=0.005)

    assert validation.cash_flow_comparison.passed is True
    assert validation.price_comparison.passed is False


# -------------------------------------------------------------------------
# 4. Yield and risk metric implementations at a common price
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
