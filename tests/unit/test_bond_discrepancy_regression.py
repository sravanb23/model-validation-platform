"""
Regression test for the historical $585.07 bond discrepancy (README §8).

History: the first QuantLib bond challenger priced the README example bond
(1,000,000 face, 5% semiannual, 5 years, issued on the curve date) on the
Treasury curve of 2026-08-31 and disagreed with the primary by $585.07. The
cause was the challenger's coupon day count, 30/360 (Bond Basis), versus the
contractual ACT/ACT (ISMA) coupon of face * rate / 2 used by the primary.

That challenger fed QuantLib the PRIMARY model's discount factors. That is no
longer allowed for challengers (CLAUDE.md rule 1), and the production
challenger now builds its own curve (see test_quantlib_bond_challenger.py).
To reproduce history faithfully, this file rebuilds that historical setup.
It is a replica of a past configuration used only to pin the finding, not a
challenger.

Inputs are the README bond and the real 2026-08-31 Treasury curve
(tests/conftest.py). The primary curve of that time placed its nodes on a
nominal k/2-year grid. ROADMAP task 1.0 has since moved them onto actual
coupon dates, so `_legacy_nominal_grid_curve` rebuilds the old curve from
the same node discount factors. Nothing was tuned: every QuantLib 30/360 variant was
tried, and Bond Basis (alias ISMA) reproduces both published numbers to the
cent. NASD gives the same result for this bond.
"""

from datetime import date

import pytest
import QuantLib as ql

from model_validation_platform.analytics_engine.curves.bootstrap import (
    ParCurveBootstrapper,
)
from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
    ZeroRatePoint,
)
from model_validation_platform.analytics_engine.fixed_income.bond_pricing import (
    BondAnalyticsEngine,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


VALUATION_DATE = date(2026, 8, 31)


def _ql_date(value: date) -> ql.Date:
    return ql.Date(value.day, value.month, value.year)


def _historical_setup_price(
    bond: FixedRateBond,
    zero_curve,
    day_counter_factory,
) -> tuple[float, list[float]]:
    """
    Historical challenger configuration: QuantLib FixedRateBond on a
    QuantLib DiscountCurve whose nodes are the PRIMARY discount factors at
    the primary payment dates (ACT/365 time).
    """

    settings = ql.Settings.instance()
    previous = settings.evaluationDate
    settings.evaluationDate = _ql_date(VALUATION_DATE)

    try:
        dates = [_ql_date(VALUATION_DATE)]
        dfs = [1.0]

        for flow in bond.cash_flows(VALUATION_DATE):
            t = (flow.payment_date - VALUATION_DATE).days / 365.0
            dates.append(_ql_date(flow.payment_date))
            dfs.append(zero_curve.discount_factor(t))

        curve = ql.DiscountCurve(dates, dfs, ql.Actual365Fixed())

        schedule = ql.Schedule(
            _ql_date(bond.issue_date),
            _ql_date(bond.maturity_date),
            ql.Period(6, ql.Months),
            ql.NullCalendar(),
            ql.Unadjusted,
            ql.Unadjusted,
            ql.DateGeneration.Backward,
            True,
        )

        ql_bond = ql.FixedRateBond(
            0,
            bond.face_value,
            schedule,
            [bond.coupon_rate],
            day_counter_factory(schedule),
            ql.Unadjusted,
            100.0,
            _ql_date(bond.issue_date),
        )
        ql_bond.setPricingEngine(
            ql.DiscountingBondEngine(ql.YieldTermStructureHandle(curve))
        )

        coupons = [
            cf.amount()
            for cf in ql_bond.cashflows()
            if cf.date() != _ql_date(bond.maturity_date)
            or cf.amount() < bond.face_value
        ]

        return ql_bond.dirtyPrice() * bond.face_value / 100.0, coupons

    finally:
        settings.evaluationDate = previous


def _legacy_nominal_grid_curve(bootstrap) -> ZeroRateCurve:
    """
    The primary zero curve as it was before task 1.0: each node's discount
    factor placed at its nominal maturity (k/2 years), with the zero rate
    expressed on that nominal time and interpolated linearly.
    """

    return ZeroRateCurve(
        curve_id="LEGACY_NOMINAL_GRID",
        curve_date=bootstrap.curve_date,
        compounding_frequency=2,
        # The interpolation of that time (before finding P2 was fixed).
        interpolation="linear_zero",
        points=[
            ZeroRatePoint(
                time_years=point.maturity_years,
                rate=2.0
                * (
                    point.discount_factor
                    ** (-1.0 / (2.0 * point.maturity_years))
                    - 1.0
                ),
            )
            for point in bootstrap.points
        ],
    )


@pytest.fixture
def readme_case(ust_par_curve_2026_08_31):
    bond = FixedRateBond(
        instrument_id="MODEL_VALIDATION_5Y_BOND",
        face_value=1_000_000.0,
        coupon_rate=0.05,
        issue_date=VALUATION_DATE,
        maturity_date=date(2031, 8, 31),
        coupon_frequency=2,
    )

    zero_curve = _legacy_nominal_grid_curve(
        ParCurveBootstrapper().bootstrap(ust_par_curve_2026_08_31)
    )

    primary_price = BondAnalyticsEngine().price_from_curve(
        bond=bond,
        curve=zero_curve,
        valuation_date=VALUATION_DATE,
    )

    return bond, zero_curve, primary_price


def test_primary_reproduces_readme_price(readme_case):
    _, _, primary_price = readme_case

    assert primary_price == pytest.approx(1_022_556.74, abs=0.005)


def test_current_primary_price_differs_from_historical(
    ust_par_curve_2026_08_31,
):
    """After task 1.0 the same bond prices at 1,022,663.20 (+106.46)."""

    bond = FixedRateBond(
        instrument_id="MODEL_VALIDATION_5Y_BOND",
        face_value=1_000_000.0,
        coupon_rate=0.05,
        issue_date=VALUATION_DATE,
        maturity_date=date(2031, 8, 31),
        coupon_frequency=2,
    )

    current = BondAnalyticsEngine().price_from_curve(
        bond=bond,
        curve=ParCurveBootstrapper()
        .bootstrap(ust_par_curve_2026_08_31)
        .zero_curve,
        valuation_date=VALUATION_DATE,
    )

    assert current == pytest.approx(1_022_663.20, abs=0.005)


def test_30_360_bond_basis_reproduces_585_gap(readme_case):
    bond, zero_curve, primary_price = readme_case

    price, coupons = _historical_setup_price(
        bond,
        zero_curve,
        lambda schedule: ql.Thirty360(ql.Thirty360.BondBasis),
    )

    assert price == pytest.approx(1_023_141.81, abs=0.005)
    assert price - primary_price == pytest.approx(585.07, abs=0.005)

    # Localization: 30/360 coupons alternate around the contractual 25,000.
    # The 28-Feb -> 31-Aug periods count 183 days: +416.67 (README figure).
    deltas = [round(c - 25_000.0, 2) for c in coupons]

    assert 416.67 in deltas
    assert deltas[:4] == [-277.78, 416.67, -138.89, 277.78]


def test_aligned_act_act_isma_closes_gap(readme_case):
    bond, zero_curve, primary_price = readme_case

    price, coupons = _historical_setup_price(
        bond,
        zero_curve,
        lambda schedule: ql.ActualActual(ql.ActualActual.ISMA, schedule),
    )

    assert price - primary_price == pytest.approx(0.0, abs=0.005)
    assert all(c == pytest.approx(25_000.0, abs=1e-9) for c in coupons)
