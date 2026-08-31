from datetime import date, datetime

from pydantic import BaseModel, Field


class MarketDataPoint(BaseModel):
    """
    Base representation of an observed market-data value.
    """

    symbol: str
    value: float

    observation_date: date
    source: str

    retrieved_at: datetime = Field(
        default_factory=datetime.utcnow
    )