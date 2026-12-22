from datetime import date, datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class DataSource(str, Enum):
    FRED = "FRED"
    US_TREASURY = "US_TREASURY"
    SEC = "SEC"
    KENNETH_FRENCH = "KENNETH_FRENCH"
    MANUAL = "MANUAL"

    # Generated / simulated data (CLAUDE.md rule 4).
    SYNTHETIC = "SYNTHETIC"


class MarketDataObservation(BaseModel):
    """
    Canonical representation of one observed market-data value.

    External providers should transform their raw data into this schema
    before the data is consumed by pricing, risk, or validation models.
    """

    series_id: str = Field(min_length=1)
    observation_date: date
    value: float

    source: DataSource

    units: str | None = None
    frequency: str | None = None

    vintage_start: date | None = None
    vintage_end: date | None = None

    retrieved_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("value")
    @classmethod
    def value_must_be_finite(cls, value: float) -> float:
        if value != value:
            raise ValueError("Market-data value cannot be NaN")

        if value in (float("inf"), float("-inf")):
            raise ValueError("Market-data value must be finite")

        return value


class MarketDataSeries(BaseModel):
    """
    Canonical representation of a time series.
    """

    series_id: str
    source: DataSource

    title: str | None = None
    units: str | None = None
    frequency: str | None = None

    observations: list[MarketDataObservation] = Field(
        default_factory=list
    )

    @property
    def observation_count(self) -> int:
        return len(self.observations)