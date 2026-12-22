from datetime import date

from pydantic import BaseModel, Field

from model_validation_platform.analytics_engine.curves.zero_curve import (
    ZeroRateCurve,
    ZeroRatePoint,
)
from model_validation_platform.instruments.fixed_income.bond import (
    FixedRateBond,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
)


class BootstrapPoint(BaseModel):
    """
    Audit record for one point generated during
    par-curve bootstrapping.

    ``maturity_years`` is the nominal tenor label
    (k/2 years for the k-th semiannual period).
    ``maturity_date`` is the actual date the
    discount factor applies to, and ``time_years``
    is that date's ACT/365 distance from the curve
    date: the time axis the zero curve and the bond
    pricer use. ``zero_rate_decimal`` is the
    semiannually compounded zero rate on that
    ACT/365 axis.
    """

    maturity_years: float = Field(gt=0)

    maturity_date: date

    time_years: float = Field(gt=0)

    par_rate_decimal: float

    discount_factor: float = Field(
        gt=0
    )

    zero_rate_decimal: float


class BootstrapResult(BaseModel):
    """
    Complete output of the par-to-zero curve
    bootstrap process.
    """

    source_curve_id: str
    curve_date: date

    compounding_frequency: int

    points: list[BootstrapPoint]

    zero_curve: ZeroRateCurve


class ParCurveBootstrapper:
    """
    Bootstrap discount factors and zero rates
    from a par yield curve.

    Assumptions:
    - rates supplied in percent by market-data layer
    - semiannual coupon convention: each period pays
      par/2 (ACT/ACT ISMA on regular periods)
    - linear interpolation of par yields onto the
      semiannual grid
    - quotes at or below 6M are treated as
      zero-equivalent rates: DF = (1 + r/2)^(-2m) for
      nominal maturity m
    - no spline fitting

    Node placement (ROADMAP task 1.0): the discount
    factor solved for period k belongs to the actual
    coupon date curve_date + 6k months (end of month
    preserved when the curve date is a month end).
    The zero-curve node sits at that date's ACT/365
    time, the same axis BondAnalyticsEngine uses, so
    a cash flow on a coupon date is discounted with
    exactly the factor solved for it.
    """

    def __init__(
        self,
        compounding_frequency: int = 2,
    ):
        if compounding_frequency <= 0:
            raise ValueError(
                "Compounding frequency must "
                "be positive."
            )

        self.compounding_frequency = (
            compounding_frequency
        )

    @staticmethod
    def _curve_nodes(
        curve: YieldCurve,
    ) -> list[tuple[float, float]]:
        """
        Convert Treasury tenors into:
            (maturity in years, decimal par rate)
        """

        nodes = sorted(
            (
                point.tenor_months / 12.0,
                point.rate / 100.0,
            )
            for point in curve.points
        )

        if not nodes:
            raise ValueError(
                "Par yield curve contains "
                "no points."
            )

        return nodes

    def _interpolate_par_rate(
        self,
        *,
        curve: YieldCurve,
        maturity_years: float,
    ) -> float:
        """
        Linear interpolation of the par curve.

        Returns the annual rate as a decimal.
        """

        nodes = self._curve_nodes(
            curve
        )

        if maturity_years < nodes[0][0]:
            raise ValueError(
                "Requested maturity is shorter "
                "than the par-curve horizon."
            )

        if maturity_years > nodes[-1][0]:
            raise ValueError(
                "Requested maturity exceeds "
                "the par-curve horizon."
            )

        for node_time, node_rate in nodes:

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

            left_time, left_rate = left
            right_time, right_rate = right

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
            "Unable to interpolate par rate."
        )

    @staticmethod
    def _node_date_and_time(
        curve_date: date,
        months: int,
    ) -> tuple[date, float]:
        """
        Actual node date ``months`` after the curve
        date, and its ACT/365 time in years.
        """

        node_date = FixedRateBond._shift_months(
            curve_date,
            months,
            preserve_end_of_month=(
                FixedRateBond._is_month_end(
                    curve_date
                )
            ),
        )

        return (
            node_date,
            (node_date - curve_date).days / 365.0,
        )

    def _discount_factor_from_zero_rate(
        self,
        *,
        rate: float,
        maturity_years: float,
    ) -> float:
        """
        Convert a zero rate into a discount factor
        under nominal periodic compounding.
        """

        frequency = (
            self.compounding_frequency
        )

        base = (
            1
            + rate / frequency
        )

        if base <= 0:
            raise ValueError(
                "Invalid rate for periodic "
                "compounding."
            )

        return base ** (
            -frequency
            * maturity_years
        )

    def _zero_rate_from_discount_factor(
        self,
        *,
        discount_factor: float,
        maturity_years: float,
    ) -> float:
        """
        Convert a discount factor into a nominal
        periodically compounded zero rate.
        """

        if discount_factor <= 0:
            raise ValueError(
                "Discount factor must "
                "be positive."
            )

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

    def bootstrap(
        self,
        curve: YieldCurve,
    ) -> BootstrapResult:

        nodes = self._curve_nodes(
            curve
        )

        maximum_maturity = (
            nodes[-1][0]
        )

        frequency = (
            self.compounding_frequency
        )

        if frequency != 2:
            raise NotImplementedError(
                "Version 1 bootstrap currently "
                "supports semiannual coupons only."
            )

        bootstrap_points: list[
            BootstrapPoint
        ] = []

        discount_factors: dict[
            float,
            float,
        ] = {}

        # -------------------------------------------------
        # Short end: <= 6 months
        #
        # Version 1 simplification:
        # treat quoted short-end par rates as
        # zero-equivalent rates under the same
        # compounding convention.
        # -------------------------------------------------

        short_nodes = [
            (
                maturity,
                rate,
            )
            for maturity, rate in nodes
            if maturity <= 0.5
        ]

        if not short_nodes:
            raise ValueError(
                "Bootstrap requires at least "
                "one curve point at or before 6M."
            )

        for (
            maturity,
            rate,
        ) in short_nodes:

            # Discount factor fixed by the nominal
            # maturity (zero-equivalent quote) ...
            discount_factor = (
                self._discount_factor_from_zero_rate(
                    rate=rate,
                    maturity_years=maturity,
                )
            )

            # ... and placed at its actual date.
            node_date, time_years = (
                self._node_date_and_time(
                    curve.curve_date,
                    int(round(maturity * 12)),
                )
            )

            bootstrap_points.append(
                BootstrapPoint(
                    maturity_years=maturity,
                    maturity_date=node_date,
                    time_years=time_years,
                    par_rate_decimal=rate,
                    discount_factor=(
                        discount_factor
                    ),
                    zero_rate_decimal=(
                        self._zero_rate_from_discount_factor(
                            discount_factor=(
                                discount_factor
                            ),
                            maturity_years=time_years,
                        )
                    ),
                )
            )

            if (
                abs(maturity - 0.5)
                < 1e-12
            ):
                discount_factors[
                    0.5
                ] = discount_factor

        if 0.5 not in discount_factors:
            raise ValueError(
                "A 6M curve point is required "
                "to start the semiannual "
                "bootstrap."
            )

        # -------------------------------------------------
        # Bootstrap 1Y onward on a semiannual grid.
        # -------------------------------------------------

        number_of_periods = int(
            maximum_maturity
            * frequency
        )

        for period_number in range(
            2,
            number_of_periods + 1,
        ):

            maturity = (
                period_number
                / frequency
            )

            par_rate = (
                self._interpolate_par_rate(
                    curve=curve,
                    maturity_years=maturity,
                )
            )

            coupon_per_period = (
                par_rate
                / frequency
            )

            prior_discount_sum = sum(
                discount_factors[
                    prior_period / frequency
                ]
                for prior_period
                in range(
                    1,
                    period_number,
                )
            )

            numerator = (
                1.0
                - coupon_per_period
                * prior_discount_sum
            )

            denominator = (
                1.0
                + coupon_per_period
            )

            discount_factor = (
                numerator
                / denominator
            )

            if discount_factor <= 0:
                raise ValueError(
                    "Bootstrap produced a "
                    "non-positive discount factor "
                    f"at {maturity} years."
                )

            discount_factors[
                maturity
            ] = discount_factor

            node_date, time_years = (
                self._node_date_and_time(
                    curve.curve_date,
                    6 * period_number,
                )
            )

            zero_rate = (
                self._zero_rate_from_discount_factor(
                    discount_factor=(
                        discount_factor
                    ),
                    maturity_years=time_years,
                )
            )

            bootstrap_points.append(
                BootstrapPoint(
                    maturity_years=maturity,
                    maturity_date=node_date,
                    time_years=time_years,
                    par_rate_decimal=par_rate,
                    discount_factor=(
                        discount_factor
                    ),
                    zero_rate_decimal=(
                        zero_rate
                    ),
                )
            )

        bootstrap_points.sort(
            key=lambda point:
                point.maturity_years
        )

        zero_curve = ZeroRateCurve(
            curve_id=(
                f"{curve.curve_id}_ZERO"
            ),
            curve_date=curve.curve_date,
            compounding_frequency=frequency,
            points=[
                ZeroRatePoint(
                    time_years=(
                        point.time_years
                    ),
                    rate=(
                        point.zero_rate_decimal
                    ),
                )
                for point
                in bootstrap_points
            ],
        )

        return BootstrapResult(
            source_curve_id=curve.curve_id,
            curve_date=curve.curve_date,
            compounding_frequency=frequency,
            points=bootstrap_points,
            zero_curve=zero_curve,
        )