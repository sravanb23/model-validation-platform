from datetime import date

import pytest

from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


def test_fixed_rate_bond_cash_flows():

    bond = FixedRateBond(
        instrument_id="TEST_BOND",
        face_value=1000.0,
        coupon_rate=0.05,
        issue_date=date(2026, 9, 1),
        maturity_date=date(2028, 9, 1),
        coupon_frequency=2,
    )

    flows = bond.cash_flows(
        valuation_date=date(
            2026,
            9,
            1,
        )
    )

    assert len(flows) == 4

    assert (
        flows[0].coupon_amount
        == pytest.approx(25.0)
    )

    assert (
        flows[0].principal_amount
        == 0.0
    )

    assert (
        flows[-1].coupon_amount
        == pytest.approx(25.0)
    )

    assert (
        flows[-1].principal_amount
        == pytest.approx(1000.0)
    )

    assert (
        flows[-1].total_amount
        == pytest.approx(1025.0)
    )