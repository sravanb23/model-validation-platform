from datetime import date

from pydantic import BaseModel
from scipy.optimize import brentq

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


class BondAnalyticsResult(BaseModel):
    """
    Complete fixed-rate bond analytics result.
    """

    instrument_id: str
    valuation_date: date

    dirty_price: float
    price_per_100: float

    yield_to_maturity: float

    macaulay_duration: float
    modified_duration: float

    convexity: float
    dv01: float

    cash_flow_count: int


class BondAnalyticsEngine:
    """
    Pricing and risk analytics for plain-vanilla
    fixed-rate bonds.
    """

    @staticmethod
    def _year_fraction(
        start_date: date,
        end_date: date,
    ) -> float:
        """
        Version 1 day-count convention:
        ACT/365 Fixed.
        """

        return (
            end_date - start_date
        ).days / 365.0

    def price_from_curve(
        self,
        *,
        bond: FixedRateBond,
        curve: ZeroRateCurve,
        valuation_date: date,
    ) -> float:

        if (
            curve.curve_date
            != valuation_date
        ):
            raise ValueError(
                "Curve date must match "
                "valuation date."
            )

        flows = bond.cash_flows(
            valuation_date
        )

        if not flows:
            raise ValueError(
                "Bond has no remaining "
                "cash flows."
            )

        present_value = 0.0

        for flow in flows:

            time_years = (
                self._year_fraction(
                    valuation_date,
                    flow.payment_date,
                )
            )

            discount_factor = (
                curve.discount_factor(
                    time_years
                )
            )

            present_value += (
                flow.total_amount
                * discount_factor
            )

        return present_value

    def price_from_yield(
        self,
        *,
        bond: FixedRateBond,
        valuation_date: date,
        yield_to_maturity: float,
    ) -> float:

        frequency = (
            bond.coupon_frequency
        )

        base = (
            1
            + yield_to_maturity
            / frequency
        )

        if base <= 0:
            raise ValueError(
                "Yield is invalid for the "
                "selected compounding frequency."
            )

        price = 0.0

        for flow in bond.cash_flows(
            valuation_date
        ):

            time_years = (
                self._year_fraction(
                    valuation_date,
                    flow.payment_date,
                )
            )

            exponent = (
                frequency
                * time_years
            )

            price += (
                flow.total_amount
                / base ** exponent
            )

        return price

    def yield_to_maturity(
        self,
        *,
        bond: FixedRateBond,
        valuation_date: date,
        market_price: float,
    ) -> float:

        if market_price <= 0:
            raise ValueError(
                "Market price must be positive."
            )

        frequency = (
            bond.coupon_frequency
        )

        def objective(
            candidate_yield: float,
        ) -> float:

            return (
                self.price_from_yield(
                    bond=bond,
                    valuation_date=valuation_date,
                    yield_to_maturity=(
                        candidate_yield
                    ),
                )
                - market_price
            )

        lower_bound = (
            -0.99 * frequency
        )

        upper_bound = 1.0

        # Expand the upper bracket if needed.
        while (
            objective(lower_bound)
            * objective(upper_bound)
            > 0
        ):

            upper_bound *= 2

            if upper_bound > 100:
                raise ValueError(
                    "Unable to bracket bond yield."
                )

        return brentq(
            objective,
            lower_bound,
            upper_bound,
        )

    def risk_metrics(
        self,
        *,
        bond: FixedRateBond,
        valuation_date: date,
        market_price: float,
        yield_to_maturity: float,
    ) -> tuple[
        float,
        float,
        float,
        float,
    ]:

        frequency = (
            bond.coupon_frequency
        )

        base = (
            1
            + yield_to_maturity
            / frequency
        )

        first_derivative = 0.0
        second_derivative = 0.0

        for flow in bond.cash_flows(
            valuation_date
        ):

            time_years = (
                self._year_fraction(
                    valuation_date,
                    flow.payment_date,
                )
            )

            n = (
                frequency
                * time_years
            )

            cash_flow = (
                flow.total_amount
            )

            first_derivative += (
                cash_flow
                * (
                    -n / frequency
                )
                * base ** (
                    -n - 1
                )
            )

            second_derivative += (
                cash_flow
                * (
                    n
                    * (n + 1)
                    / (
                        frequency
                        ** 2
                    )
                )
                * base ** (
                    -n - 2
                )
            )

        modified_duration = (
            -first_derivative
            / market_price
        )

        macaulay_duration = (
            modified_duration
            * base
        )

        convexity = (
            second_derivative
            / market_price
        )

        bumped_price = (
            self.price_from_yield(
                bond=bond,
                valuation_date=valuation_date,
                yield_to_maturity=(
                    yield_to_maturity
                    + 0.0001
                ),
            )
        )

        dv01 = (
            market_price
            - bumped_price
        )

        return (
            macaulay_duration,
            modified_duration,
            convexity,
            dv01,
        )

    def analyze(
        self,
        *,
        bond: FixedRateBond,
        curve: ZeroRateCurve,
        valuation_date: date,
    ) -> BondAnalyticsResult:

        price = self.price_from_curve(
            bond=bond,
            curve=curve,
            valuation_date=valuation_date,
        )

        ytm = self.yield_to_maturity(
            bond=bond,
            valuation_date=valuation_date,
            market_price=price,
        )

        (
            macaulay_duration,
            modified_duration,
            convexity,
            dv01,
        ) = self.risk_metrics(
            bond=bond,
            valuation_date=valuation_date,
            market_price=price,
            yield_to_maturity=ytm,
        )

        return BondAnalyticsResult(
            instrument_id=(
                bond.instrument_id
            ),
            valuation_date=valuation_date,
            dirty_price=price,
            price_per_100=(
                price
                / bond.face_value
                * 100
            ),
            yield_to_maturity=ytm,
            macaulay_duration=(
                macaulay_duration
            ),
            modified_duration=(
                modified_duration
            ),
            convexity=convexity,
            dv01=dv01,
            cash_flow_count=len(
                bond.cash_flows(
                    valuation_date
                )
            ),
        )
        