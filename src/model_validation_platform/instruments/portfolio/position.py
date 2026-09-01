from pydantic import BaseModel, Field


class Position(BaseModel):
    """
    One portfolio holding.

    Version 1 keeps the position object intentionally simple:
    it references an instrument and stores the current economic
    exposure represented by that holding.
    """

    position_id: str = Field(min_length=1)
    instrument_id: str = Field(min_length=1)

    quantity: float

    market_price: float | None = None
    market_value: float

    currency: str = "USD"

    @property
    def is_long(self) -> bool:
        return self.quantity > 0

    @property
    def is_short(self) -> bool:
        return self.quantity < 0