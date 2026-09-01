from pydantic import BaseModel, Field

from model_validation_platform.instruments.portfolio.position import (
    Position,
)


class Portfolio(BaseModel):
    """
    Collection of positions used by portfolio analytics
    and risk engines.
    """

    portfolio_id: str = Field(min_length=1)
    name: str | None = None

    positions: list[Position] = Field(
        default_factory=list
    )

    base_currency: str = "USD"

    @property
    def position_count(self) -> int:
        return len(self.positions)

    @property
    def market_value(self) -> float:
        return sum(
            position.market_value
            for position in self.positions
        )

    @property
    def gross_exposure(self) -> float:
        return sum(
            abs(position.market_value)
            for position in self.positions
        )

    @property
    def net_exposure(self) -> float:
        return self.market_value

    def get_position(
        self,
        position_id: str,
    ) -> Position:
        for position in self.positions:
            if position.position_id == position_id:
                return position

        raise KeyError(
            f"Position '{position_id}' "
            f"not found in portfolio '{self.portfolio_id}'."
        )