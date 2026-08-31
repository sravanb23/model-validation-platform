from datetime import date, datetime, timezone

from pydantic import BaseModel, Field, field_validator

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)


class YieldCurvePoint(BaseModel):
    """
    One tenor/rate point on a yield curve.
    """

    tenor: str = Field(min_length=1)
    tenor_months: float = Field(gt=0)
    rate: float
    units: str = "Percent"

    @field_validator("rate")
    @classmethod
    def rate_must_be_finite(cls, value: float) -> float:
        if value != value:
            raise ValueError("Yield-curve rate cannot be NaN")

        if value in (float("inf"), float("-inf")):
            raise ValueError("Yield-curve rate must be finite")

        return value


class YieldCurve(BaseModel):
    """
    Canonical representation of a yield curve for one valuation date.
    """

    curve_id: str
    curve_date: date
    source: DataSource

    points: list[YieldCurvePoint] = Field(default_factory=list)

    retrieved_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @property
    def point_count(self) -> int:
        return len(self.points)

    def get_rate(self, tenor: str) -> float:
        """
        Return the rate for a requested tenor.
        """

        for point in self.points:
            if point.tenor == tenor:
                return point.rate

        raise KeyError(
            f"Tenor '{tenor}' not found in curve '{self.curve_id}'."
        )