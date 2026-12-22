from datetime import date
from math import exp, log
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    model_validator,
)


class ZeroRatePoint(BaseModel):
    """
    One zero-rate observation.

    Rates are stored as decimals:
        0.05 = 5%
    """

    time_years: float = Field(
        gt=0
    )

    rate: float


class ZeroRateCurve(BaseModel):
    """
    Discount curve defined by zero-rate nodes
    (periodic compounding, ACT/365 time from the
    curve date).

    Interpolation convention (ROADMAP finding P2):
    ``log_linear_discount`` (default) interpolates
    log discount factors linearly in time from an
    implicit node DF(0) = 1, i.e. piecewise-constant
    forward rates, the same scheme as QuantLib's
    PiecewiseLogLinearDiscount. ``linear_zero`` is
    the legacy scheme (linear zero rates, flat
    before the first node), kept only to reproduce
    historical results.

    Requests beyond the last node raise ValueError.
    """

    curve_id: str

    curve_date: date

    points: list[ZeroRatePoint]

    compounding_frequency: int = Field(
        default=2,
        gt=0,
    )

    interpolation: Literal[
        "log_linear_discount",
        "linear_zero",
    ] = "log_linear_discount"

    @model_validator(mode="after")
    def validate_points(
        self,
    ) -> "ZeroRateCurve":

        if not self.points:
            raise ValueError(
                "Zero-rate curve must contain "
                "at least one point."
            )

        times = [
            point.time_years
            for point in self.points
        ]

        if (
            len(times)
            != len(set(times))
        ):
            raise ValueError(
                "Zero-rate curve contains "
                "duplicate maturities."
            )

        self.points.sort(
            key=lambda point:
                point.time_years
        )

        return self

    def _node_discount_factor(
        self,
        point: ZeroRatePoint,
    ) -> float:

        base = (
            1.0
            + point.rate
            / self.compounding_frequency
        )

        if base <= 0:
            raise ValueError(
                "Invalid zero rate for "
                "periodic compounding."
            )

        return base ** (
            -self.compounding_frequency
            * point.time_years
        )

    def _check_time(
        self,
        time_years: float,
    ) -> None:

        if time_years <= 0:
            raise ValueError(
                "Time must be positive."
            )

        if (
            time_years
            > self.points[-1].time_years
        ):
            raise ValueError(
                "Requested maturity exceeds "
                "the zero-curve horizon."
            )

    def _linear_zero_rate(
        self,
        time_years: float,
    ) -> float:
        """
        LEGACY: linear interpolation of zero rates,
        flat extrapolation before the first node.
        """

        points = self.points

        if time_years <= points[0].time_years:
            return points[0].rate

        for left, right in zip(
            points[:-1],
            points[1:],
        ):

            if (
                left.time_years
                <= time_years
                <= right.time_years
            ):

                weight = (
                    (time_years - left.time_years)
                    / (right.time_years - left.time_years)
                )

                return (
                    left.rate
                    + weight
                    * (right.rate - left.rate)
                )

        raise RuntimeError(
            "Unable to interpolate zero rate."
        )

    def _log_linear_discount_factor(
        self,
        time_years: float,
    ) -> float:
        """
        Linear interpolation of log discount factors
        in time, between the implicit node
        (t = 0, DF = 1) and the curve nodes:
        piecewise-constant forward rates.
        """

        nodes = [(0.0, 1.0)] + [
            (
                point.time_years,
                self._node_discount_factor(point),
            )
            for point in self.points
        ]

        for (left_time, left_df), (
            right_time,
            right_df,
        ) in zip(nodes[:-1], nodes[1:]):

            if (
                left_time
                <= time_years
                <= right_time
            ):

                weight = (
                    (time_years - left_time)
                    / (right_time - left_time)
                )

                return exp(
                    (1.0 - weight) * log(left_df)
                    + weight * log(right_df)
                )

        raise RuntimeError(
            "Unable to interpolate discount factor."
        )

    def discount_factor(
        self,
        time_years: float,
    ) -> float:

        self._check_time(time_years)

        if self.interpolation == "linear_zero":

            rate = self._linear_zero_rate(
                time_years
            )

            base = (
                1.0
                + rate
                / self.compounding_frequency
            )

            if base <= 0:
                raise ValueError(
                    "Invalid zero rate for "
                    "periodic compounding."
                )

            return base ** (
                -self.compounding_frequency
                * time_years
            )

        return self._log_linear_discount_factor(
            time_years
        )

    def zero_rate(
        self,
        time_years: float,
    ) -> float:
        """
        Periodically compounded zero rate at
        ``time_years``, consistent with
        ``discount_factor``.
        """

        self._check_time(time_years)

        if self.interpolation == "linear_zero":
            return self._linear_zero_rate(
                time_years
            )

        frequency = self.compounding_frequency

        return frequency * (
            self.discount_factor(time_years)
            ** (-1.0 / (frequency * time_years))
            - 1.0
        )
