from datetime import date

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
    Discount curve represented by interpolated
    zero rates.

    Version 1 uses nominal periodic compounding.
    """

    curve_id: str

    curve_date: date

    points: list[ZeroRatePoint]

    compounding_frequency: int = Field(
        default=2,
        gt=0,
    )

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

    def zero_rate(
        self,
        time_years: float,
    ) -> float:
        """
        Linear interpolation of zero rates.
        """

        if time_years <= 0:
            raise ValueError(
                "Time must be positive."
            )

        points = self.points

        # Flat short-end extrapolation.
        if (
            time_years
            <= points[0].time_years
        ):
            return points[0].rate

        if (
            time_years
            > points[-1].time_years
        ):
            raise ValueError(
                "Requested maturity exceeds "
                "the zero-curve horizon."
            )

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
                    (
                        time_years
                        - left.time_years
                    )
                    /
                    (
                        right.time_years
                        - left.time_years
                    )
                )

                return (
                    left.rate
                    + weight
                    * (
                        right.rate
                        - left.rate
                    )
                )

        raise RuntimeError(
            "Unable to interpolate zero rate."
        )

    def discount_factor(
        self,
        time_years: float,
    ) -> float:
        """
        Convert the interpolated zero rate
        into a discount factor.
        """

        rate = self.zero_rate(
            time_years
        )

        frequency = (
            self.compounding_frequency
        )

        base = (
            1
            + rate / frequency
        )

        if base <= 0:
            raise ValueError(
                "Invalid zero rate for "
                "periodic compounding."
            )

        return base ** (
            -frequency
            * time_years
        )