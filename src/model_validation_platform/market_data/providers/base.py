from abc import ABC, abstractmethod
from datetime import date

from model_validation_platform.market_data.schemas.market_data import (
    MarketDataSeries,
)


class MarketDataProvider(ABC):
    """
    Common interface implemented by all external market-data providers.
    """

    @abstractmethod
    def get_series(
        self,
        series_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> MarketDataSeries:
        """
        Retrieve and normalize a market-data series.
        """
        raise NotImplementedErrorss