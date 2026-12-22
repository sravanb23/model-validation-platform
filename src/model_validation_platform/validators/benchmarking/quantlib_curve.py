from calendar import monthrange
from datetime import date

import QuantLib as ql
from pydantic import BaseModel, Field

from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
)


class QuantLibCurvePoint(BaseModel):
    """
    One node from the independent QuantLib
    curve-construction challenger.
    """

    maturity_years: float = Field(gt=0)
    maturity_date: date

    par_rate_decimal: float

    discount_factor: float = Field(gt=0)

    # Semiannually compounded zero rate on an
    # ACT/365 Fixed time axis from the curve date to
    # maturity_date (measured by QuantLib), the
    # declared basis shared with the primary curve.
    zero_rate_decimal: float

    helper_type: str

    target_price: float
    model_price: float
    quote_repricing_error: float


class QuantLibCurveResult(BaseModel):
    """
    Complete QuantLib challenger curve result.
    """

    source_curve_id: str
    curve_date: date

    compounding_frequency: int

    points: list[QuantLibCurvePoint]

    @property
    def point_count(self) -> int:
        return len(self.points)

    @property
    def max_quote_repricing_error(self) -> float:

        if not self.points:
            return 0.0

        return max(
            point.quote_repricing_error
            for point in self.points
        )


class QuantLibParCurveChallenger:
    """
    Independent QuantLib bootstrap challenger.

    Scope:
    - 1M-4M bill quotes as zero-coupon helpers
      (same zero-equivalent assumption as the
      primary; finding P3)
    - common 6M anchor
    - independently interpolated par rates
    - synthetic semiannual par bonds
    - QuantLib BondHelper bootstrapping
    - PiecewiseLogLinearDiscount term structure
    """

    def __init__(
        self,
        compounding_frequency: int = 2,
    ):

        if compounding_frequency != 2:
            raise NotImplementedError(
                "Version 1 challenger supports "
                "semiannual compounding only."
            )

        self.compounding_frequency = (
            compounding_frequency
        )

    # -------------------------------------------------
    # Date utilities
    # -------------------------------------------------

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
    def _shift_months(
        value: date,
        months: int,
        preserve_end_of_month: bool,
    ) -> date:

        total_months = (
            value.year * 12
            + value.month
            - 1
            + months
        )

        year = (
            total_months // 12
        )

        month = (
            total_months % 12
        ) + 1

        last_day = monthrange(
            year,
            month,
        )[1]

        if preserve_end_of_month:
            day = last_day
        else:
            day = min(
                value.day,
                last_day,
            )

        return date(
            year,
            month,
            day,
        )

    # -------------------------------------------------
    # Independent par interpolation
    # -------------------------------------------------

    @staticmethod
    def _curve_nodes(
        curve: YieldCurve,
    ) -> list[
        tuple[float, float]
    ]:

        nodes = sorted(
            (
                point.tenor_months / 12.0,
                point.rate / 100.0,
            )
            for point in curve.points
        )

        if not nodes:
            raise ValueError(
                "Source par curve contains "
                "no observations."
            )

        return nodes

    def _interpolate_par_rate(
        self,
        *,
        curve: YieldCurve,
        maturity_years: float,
    ) -> float:
        """
        Independent linear interpolation.

        We intentionally do not call the primary
        bootstrapper's interpolation method.
        """

        nodes = self._curve_nodes(
            curve
        )

        if (
            maturity_years
            < nodes[0][0]
            or maturity_years
            > nodes[-1][0]
        ):
            raise ValueError(
                "Requested maturity lies outside "
                "the source par curve."
            )

        for (
            node_time,
            node_rate,
        ) in nodes:

            if (
                abs(
                    maturity_years
                    - node_time
                )
                < 1e-12
            ):
                return node_rate

        for (
            left,
            right,
        ) in zip(
            nodes[:-1],
            nodes[1:],
        ):

            (
                left_time,
                left_rate,
            ) = left

            (
                right_time,
                right_rate,
            ) = right

            if (
                left_time
                < maturity_years
                < right_time
            ):

                weight = (
                    maturity_years
                    - left_time
                ) / (
                    right_time
                    - left_time
                )

                return (
                    left_rate
                    + weight
                    * (
                        right_rate
                        - left_rate
                    )
                )

        raise RuntimeError(
            "Unable to interpolate "
            "challenger par rate."
        )

    # -------------------------------------------------
    # Rate/discount conversions
    # -------------------------------------------------

    def _discount_factor_from_zero(
        self,
        *,
        zero_rate: float,
        maturity_years: float,
    ) -> float:

        frequency = (
            self.compounding_frequency
        )

        return (
            1.0
            + zero_rate
            / frequency
        ) ** (
            -frequency
            * maturity_years
        )

    def _zero_rate_from_discount(
        self,
        *,
        discount_factor: float,
        maturity_years: float,
    ) -> float:

        frequency = (
            self.compounding_frequency
        )

        return frequency * (
            discount_factor
            ** (
                -1.0
                / (
                    frequency
                    * maturity_years
                )
            )
            - 1.0
        )

    # -------------------------------------------------
    # Synthetic instruments
    # -------------------------------------------------

    def _build_schedule(
        self,
        *,
        start_date: date,
        maturity_date: date,
    ) -> ql.Schedule:

        ql_start = self._to_ql_date(
            start_date
        )

        ql_maturity = self._to_ql_date(
            maturity_date
        )

        return ql.Schedule(
            ql_start,
            ql_maturity,
            ql.Period(
                6,
                ql.Months,
            ),
            ql.NullCalendar(),
            ql.Unadjusted,
            ql.Unadjusted,
            ql.DateGeneration.Backward,
            self._is_month_end(
                maturity_date
            ),
        )

    def _build_synthetic_bond(
        self,
        *,
        start_date: date,
        maturity_date: date,
        coupon_rate: float,
    ) -> ql.FixedRateBond:

        schedule = self._build_schedule(
            start_date=start_date,
            maturity_date=maturity_date,
        )

        day_counter = ql.ActualActual(
            ql.ActualActual.ISMA,
            schedule,
        )

        return ql.FixedRateBond(
            0,
            100.0,
            schedule,
            [
                coupon_rate
            ],
            day_counter,
            ql.Unadjusted,
            100.0,
            self._to_ql_date(
                start_date
            ),
        )

    # -------------------------------------------------
    # Challenger bootstrap
    # -------------------------------------------------

    def build_term_structure(
        self,
        curve: YieldCurve,
    ) -> tuple[
        ql.YieldTermStructure,
        list[tuple],
    ]:
        """
        Build the independent QuantLib discount curve
        from raw par quotes and return it with the
        helper records used to construct it.

        The caller must set
        ``ql.Settings.instance().evaluationDate`` to
        ``curve.curve_date`` before calling, and keep
        it there while the returned term structure is
        used: the synthetic helper bonds settle on the
        evaluation date, so changing it would trigger
        a re-bootstrap against a different date.
        """

        reference_date = (
            curve.curve_date
        )

        ql_reference_date = (
            self._to_ql_date(
                reference_date
            )
        )

        if (
            ql.Settings.instance().evaluationDate
            != ql_reference_date
        ):
            raise ValueError(
                "QuantLib evaluation date must equal "
                "the curve date before building the "
                "term structure."
            )

        maximum_maturity = max(
            point.tenor_months
            / 12.0
            for point in curve.points
        )

        preserve_end_of_month = (
            self._is_month_end(
                reference_date
            )
        )

        helpers = []

        helper_records = []

        # -----------------------------------------
        # Bill quotes below 6M (ROADMAP finding P3).
        #
        # The same raw 1M-4M quotes the primary
        # uses, read and converted here by the
        # challenger's own code. Same stated
        # economic assumption as the 6M anchor:
        # a quote at nominal maturity m is a
        # zero-equivalent rate, so
        # DF = (1 + r/2)^(-2m), and QuantLib fits a
        # zero-coupon bond maturing on the actual
        # date m months out.
        # -----------------------------------------

        for (
            bill_maturity,
            bill_rate,
        ) in self._curve_nodes(curve):

            if bill_maturity >= 0.5:
                continue

            bill_date = self._shift_months(
                reference_date,
                int(round(bill_maturity * 12)),
                preserve_end_of_month,
            )

            bill_df = (
                self._discount_factor_from_zero(
                    zero_rate=bill_rate,
                    maturity_years=bill_maturity,
                )
            )

            bill_bond = self._build_synthetic_bond(
                start_date=reference_date,
                maturity_date=bill_date,
                coupon_rate=0.0,
            )

            bill_target_price = 100.0 * bill_df

            helpers.append(
                ql.BondHelper(
                    ql.QuoteHandle(
                        ql.SimpleQuote(
                            bill_target_price
                        )
                    ),
                    bill_bond,
                )
            )

            helper_records.append(
                (
                    bill_maturity,
                    bill_date,
                    bill_rate,
                    "ZERO_COUPON_BILL",
                    bill_target_price,
                    bill_bond,
                )
            )

        # -----------------------------------------
        # Common 6M anchor.
        #
        # This intentionally uses the same
        # short-end economic assumption as the
        # primary model:
        #
        # Treasury 6M rate is treated as a
        # zero-equivalent rate.
        #
        # QuantLib independently bootstraps
        # everything after this anchor.
        # -----------------------------------------

        six_month_rate = (
            self._interpolate_par_rate(
                curve=curve,
                maturity_years=0.5,
            )
        )

        six_month_df = (
            self._discount_factor_from_zero(
                zero_rate=(
                    six_month_rate
                ),
                maturity_years=0.5,
            )
        )

        six_month_date = (
            self._shift_months(
                reference_date,
                6,
                preserve_end_of_month,
            )
        )

        six_month_bond = (
            self._build_synthetic_bond(
                start_date=reference_date,
                maturity_date=(
                    six_month_date
                ),
                coupon_rate=0.0,
            )
        )

        six_month_target_price = (
            100.0
            * six_month_df
        )

        helpers.append(
            ql.BondHelper(
                ql.QuoteHandle(
                    ql.SimpleQuote(
                        six_month_target_price
                    )
                ),
                six_month_bond,
            )
        )

        helper_records.append(
            (
                0.5,
                six_month_date,
                six_month_rate,
                "ZERO_COUPON_ANCHOR",
                six_month_target_price,
                six_month_bond,
            )
        )

        # -----------------------------------------
        # Synthetic par bonds:
        # 1Y, 1.5Y, 2Y ... maximum maturity.
        # -----------------------------------------

        number_of_periods = int(
            maximum_maturity
            * self.compounding_frequency
        )

        for period_number in range(
            2,
            number_of_periods + 1,
        ):

            maturity_years = (
                period_number
                / self.compounding_frequency
            )

            par_rate = (
                self._interpolate_par_rate(
                    curve=curve,
                    maturity_years=(
                        maturity_years
                    ),
                )
            )

            maturity_months = int(
                round(
                    maturity_years
                    * 12
                )
            )

            maturity_date = (
                self._shift_months(
                    reference_date,
                    maturity_months,
                    preserve_end_of_month,
                )
            )

            synthetic_bond = (
                self._build_synthetic_bond(
                    start_date=(
                        reference_date
                    ),
                    maturity_date=(
                        maturity_date
                    ),
                    coupon_rate=par_rate,
                )
            )

            target_price = 100.0

            helpers.append(
                ql.BondHelper(
                    ql.QuoteHandle(
                        ql.SimpleQuote(
                            target_price
                        )
                    ),
                    synthetic_bond,
                )
            )

            helper_records.append(
                (
                    maturity_years,
                    maturity_date,
                    par_rate,
                    "PAR_BOND",
                    target_price,
                    synthetic_bond,
                )
            )

        # -----------------------------------------
        # Independent QuantLib term structure
        # -----------------------------------------

        term_structure = (
            ql.PiecewiseLogLinearDiscount(
                ql_reference_date,
                helpers,
                ql.Actual365Fixed(),
            )
        )

        # Trigger bootstrap immediately.
        final_maturity_date = (
            helper_records[-1][1]
        )

        term_structure.discount(
            self._to_ql_date(
                final_maturity_date
            )
        )

        return term_structure, helper_records

    def bootstrap(
        self,
        curve: YieldCurve,
    ) -> QuantLibCurveResult:

        reference_date = (
            curve.curve_date
        )

        ql_reference_date = (
            self._to_ql_date(
                reference_date
            )
        )

        previous_evaluation_date = (
            ql.Settings.instance()
            .evaluationDate
        )

        ql.Settings.instance().evaluationDate = (
            ql_reference_date
        )

        try:

            (
                term_structure,
                helper_records,
            ) = self.build_term_structure(
                curve
            )

            handle = (
                ql.YieldTermStructureHandle(
                    term_structure
                )
            )

            pricing_engine = (
                ql.DiscountingBondEngine(
                    handle
                )
            )

            challenger_points = []

            for (
                maturity_years,
                maturity_date,
                par_rate,
                helper_type,
                target_price,
                synthetic_bond,
            ) in helper_records:

                ql_maturity_date = (
                    self._to_ql_date(
                        maturity_date
                    )
                )

                discount_factor = (
                    term_structure.discount(
                        ql_maturity_date
                    )
                )

                act365_time = (
                    ql.Actual365Fixed().yearFraction(
                        term_structure.referenceDate(),
                        ql_maturity_date,
                    )
                )

                zero_rate = (
                    self._zero_rate_from_discount(
                        discount_factor=(
                            discount_factor
                        ),
                        maturity_years=act365_time,
                    )
                )

                synthetic_bond.setPricingEngine(
                    pricing_engine
                )

                model_price = (
                    synthetic_bond.cleanPrice()
                )

                repricing_error = abs(
                    model_price
                    - target_price
                )

                challenger_points.append(
                    QuantLibCurvePoint(
                        maturity_years=(
                            maturity_years
                        ),
                        maturity_date=(
                            maturity_date
                        ),
                        par_rate_decimal=(
                            par_rate
                        ),
                        discount_factor=(
                            discount_factor
                        ),
                        zero_rate_decimal=(
                            zero_rate
                        ),
                        helper_type=(
                            helper_type
                        ),
                        target_price=(
                            target_price
                        ),
                        model_price=(
                            model_price
                        ),
                        quote_repricing_error=(
                            repricing_error
                        ),
                    )
                )

            return QuantLibCurveResult(
                source_curve_id=(
                    curve.curve_id
                ),
                curve_date=(
                    curve.curve_date
                ),
                compounding_frequency=(
                    self.compounding_frequency
                ),
                points=challenger_points,
            )

        finally:

            ql.Settings.instance().evaluationDate = (
                previous_evaluation_date
            )