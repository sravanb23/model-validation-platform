from calendar import monthrange
from datetime import date

import QuantLib as ql
from pydantic import BaseModel

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)


class ChallengerCashFlow(BaseModel):
    payment_date: date
    total_amount: float


class QuantLibBondResult(BaseModel):
    """
    Independent fixed-rate bond analytics
    produced by QuantLib.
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

    cash_flows: list[ChallengerCashFlow]

    @property
    def cash_flow_count(self) -> int:
        return len(self.cash_flows)


class QuantLibBondChallenger:
    """
    QuantLib adapter used as an independent
    challenger implementation.

    Validation scope for Version 1:
    - coupon schedule
    - contractual cash flows
    - discounted bond price

    The discount factors themselves are supplied
    from the same canonical ZeroRateCurve so that
    we isolate pricing-engine differences from
    curve-construction differences.
    """

    @staticmethod
    def _to_ql_date(
        value: date,
    ) -> ql.Date:

        return ql.Date(
            value.day,
            value.month,
            value.year,
        )

    @staticmethod
    def _to_python_date(
        value: ql.Date,
    ) -> date:

        return date(
            value.year(),
            value.month(),
            value.dayOfMonth(),
        )

    @staticmethod
    def _is_month_end(
        value: date,
    ) -> bool:

        return (
            value.day
            == monthrange(
                value.year,
                value.month,
            )[1]
        )

    @staticmethod
    def _frequency_period(
        frequency: int,
    ) -> ql.Period:

        mapping = {
            1: ql.Period(
                1,
                ql.Years,
            ),
            2: ql.Period(
                6,
                ql.Months,
            ),
            4: ql.Period(
                3,
                ql.Months,
            ),
        }

        try:
            return mapping[frequency]

        except KeyError as exc:
            raise ValueError(
                "Unsupported coupon frequency "
                f"{frequency}."
            ) from exc

    @staticmethod
    def _frequency_enum(
        frequency: int,
    ):
        mapping = {
            1: ql.Annual,
            2: ql.Semiannual,
            4: ql.Quarterly,
        }

        try:
            return mapping[frequency]

        except KeyError as exc:
            raise ValueError(
                "Unsupported coupon frequency "
                f"{frequency}."
            ) from exc

    def _build_discount_curve(
        self,
        *,
        bond: FixedRateBond,
        curve: ZeroRateCurve,
        valuation_date: date,
    ) -> ql.DiscountCurve:
        """
        Build a QuantLib discount curve whose nodes
        are the exact contractual payment dates.

        This deliberately feeds QuantLib the same
        discount factors used by our primary engine.
        """

        ql_dates = [
            self._to_ql_date(
                valuation_date
            )
        ]

        discount_factors = [
            1.0
        ]

        for flow in bond.cash_flows(
            valuation_date
        ):

            time_years = (
                flow.payment_date
                - valuation_date
            ).days / 365.0

            ql_dates.append(
                self._to_ql_date(
                    flow.payment_date
                )
            )

            discount_factors.append(
                curve.discount_factor(
                    time_years
                )
            )

        return ql.DiscountCurve(
            ql_dates,
            discount_factors,
            ql.Actual365Fixed(),
        )

    def _build_bond(
        self,
        bond: FixedRateBond,
    ) -> ql.FixedRateBond:

        issue_date = self._to_ql_date(
            bond.issue_date
        )

        maturity_date = self._to_ql_date(
            bond.maturity_date
        )

        calendar = ql.NullCalendar()

        schedule = ql.Schedule(
            issue_date,
            maturity_date,
            self._frequency_period(
                bond.coupon_frequency
            ),
            calendar,
            ql.Unadjusted,
            ql.Unadjusted,
            ql.DateGeneration.Backward,
            self._is_month_end(
                bond.maturity_date
            ),
        )

        day_counter = ql.ActualActual(
            ql.ActualActual.ISMA,
            schedule,
        )

        return ql.FixedRateBond(
            0,
            bond.face_value,
            schedule,
            [
                bond.coupon_rate
            ],
            day_counter,
            ql.Unadjusted,
            100.0,
            issue_date,
        )

    def value(
        self,
        *,
        bond: FixedRateBond,
        curve: ZeroRateCurve,
        valuation_date: date,
    ) -> QuantLibBondResult:

        if (
            curve.curve_date
            != valuation_date
        ):
            raise ValueError(
                "Curve date must match "
                "valuation date."
            )

        settings = ql.Settings.instance()

        previous_evaluation_date = (
            settings.evaluationDate
        )

        ql_valuation_date = (
            self._to_ql_date(
                valuation_date
            )
        )

        try:

            settings.evaluationDate = (
                ql_valuation_date
            )

            discount_curve = (
                self._build_discount_curve(
                    bond=bond,
                    curve=curve,
                    valuation_date=valuation_date,
                )
            )

            curve_handle = (
                ql.YieldTermStructureHandle(
                    discount_curve
                )
            )

            pricing_engine = (
                ql.DiscountingBondEngine(
                    curve_handle
                )
            )

            ql_bond = self._build_bond(
                bond
            )

            ql_bond.setPricingEngine(
                pricing_engine
            )

            price_per_100 = (
                ql_bond.dirtyPrice()
            )

            dirty_price = (
                price_per_100
                * bond.face_value
                / 100.0
            )

            (
                yield_to_maturity,
                macaulay_duration,
                modified_duration,
                convexity,
                dv01,
            ) = self._calculate_risk_metrics(
                ql_bond=ql_bond,
                bond=bond,
                valuation_date=valuation_date,
            )

            grouped_cash_flows: dict[
                date,
                float,
            ] = {}

            for cash_flow in (
                ql_bond.cashflows()
            ):

                payment_date = (
                    self._to_python_date(
                        cash_flow.date()
                    )
                )

                if (
                    payment_date
                    <= valuation_date
                ):
                    continue

                grouped_cash_flows[
                    payment_date
                ] = (
                    grouped_cash_flows.get(
                        payment_date,
                        0.0,
                    )
                    + cash_flow.amount()
                )

            challenger_flows = [
                ChallengerCashFlow(
                    payment_date=payment_date,
                    total_amount=amount,
                )
                for payment_date, amount
                in sorted(
                    grouped_cash_flows.items()
                )
            ]

            return QuantLibBondResult(
                instrument_id=bond.instrument_id,
                valuation_date=valuation_date,

                dirty_price=dirty_price,
                price_per_100=price_per_100,

                yield_to_maturity=(
                    yield_to_maturity
                ),

                macaulay_duration=(
                    macaulay_duration
                ),

                modified_duration=(
                    modified_duration
                ),

                convexity=convexity,
                dv01=dv01,

                cash_flows=challenger_flows,
            )

        finally:

            settings.evaluationDate = (
                previous_evaluation_date
            )

    def _calculate_risk_metrics(
        self,
        *,
        ql_bond: ql.FixedRateBond,
        bond: FixedRateBond,
        valuation_date: date,
    ) -> tuple[
        float,
        float,
        float,
        float,
        float,
    ]:
        """
        Calculate yield and yield-based risk metrics
        independently using QuantLib.

        Conventions intentionally match the primary
        model-validation scope:

        - ACT/365 Fixed
        - compounded yield
        - coupon-frequency compounding
        - zero settlement lag
        """

        day_counter = ql.Actual365Fixed()

        frequency = self._frequency_enum(
            bond.coupon_frequency
        )

        settlement_date = self._to_ql_date(
            valuation_date
        )

        # -------------------------------------------------
        # Yield to maturity
        #
        # QuantLib solves the IRR from the bond price
        # generated by its independent pricing engine.
        # -------------------------------------------------

        yield_to_maturity = (
            ql_bond.bondYield(
                day_counter,
                ql.Compounded,
                frequency,
                1.0e-12,
                1000,
            )
        )

        # -------------------------------------------------
        # Duration
        # -------------------------------------------------

        macaulay_duration = (
            ql.BondFunctions.duration(
                ql_bond,
                yield_to_maturity,
                day_counter,
                ql.Compounded,
                frequency,
                ql.Duration.Macaulay,
                settlement_date,
            )
        )

        modified_duration = (
            ql.BondFunctions.duration(
                ql_bond,
                yield_to_maturity,
                day_counter,
                ql.Compounded,
                frequency,
                ql.Duration.Modified,
                settlement_date,
            )
        )

        # -------------------------------------------------
        # Convexity
        # -------------------------------------------------

        convexity = (
            ql.BondFunctions.convexity(
                ql_bond,
                yield_to_maturity,
                day_counter,
                ql.Compounded,
                frequency,
                settlement_date,
            )
        )

        # -------------------------------------------------
        # DV01
        #
        # Our primary engine defines DV01 as:
        #
        #     P(y) - P(y + 1 bp)
        #
        # Use QuantLib's independent yield-pricing
        # implementation with the same definition.
        # -------------------------------------------------

        base_price_per_100 = (
            ql_bond.dirtyPrice(
                yield_to_maturity,
                day_counter,
                ql.Compounded,
                frequency,
            )
        )

        bumped_price_per_100 = (
            ql_bond.dirtyPrice(
                yield_to_maturity + 0.0001,
                day_counter,
                ql.Compounded,
                frequency,
            )
        )

        dv01 = (
            base_price_per_100
            - bumped_price_per_100
        ) * bond.face_value / 100.0

        return (
            yield_to_maturity,
            macaulay_duration,
            modified_duration,
            convexity,
            dv01,
        )