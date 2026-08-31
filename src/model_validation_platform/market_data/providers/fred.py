from datetime import date

import requests

from model_validation_platform.config.settings import settings
from model_validation_platform.market_data.providers.base import (
    MarketDataProvider,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
    MarketDataObservation,
    MarketDataSeries,
)


class FredProvider(MarketDataProvider):
    BASE_URL = "https://api.stlouisfed.org/fred"

    def __init__(
        self,
        api_key: str | None = None,
        timeout: int = 30,
    ):
        self.api_key = api_key or settings.fred_api_key
        self.timeout = timeout

        if not self.api_key:
            raise ValueError(
                "FRED API key is required. "
                "Set FRED_API_KEY in your .env file."
            )

    def _request(
        self,
        endpoint: str,
        params: dict,
    ) -> dict:
        request_params = {
            **params,
            "api_key": self.api_key,
            "file_type": "json",
        }

        response = requests.get(
            f"{self.BASE_URL}/{endpoint}",
            params=request_params,
            timeout=self.timeout,
        )

        response.raise_for_status()

        return response.json()

    def get_series(
        self,
        series_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> MarketDataSeries:

        metadata = self._get_series_metadata(series_id)

        params = {
            "series_id": series_id,
            "sort_order": "asc",
        }

        if start_date:
            params["observation_start"] = start_date.isoformat()

        if end_date:
            params["observation_end"] = end_date.isoformat()

        payload = self._request(
            "series/observations",
            params,
        )

        observations: list[MarketDataObservation] = []

        for raw_observation in payload.get("observations", []):

            raw_value = raw_observation["value"]

            # FRED uses "." for missing observations.
            if raw_value == ".":
                continue

            observations.append(
                MarketDataObservation(
                    series_id=series_id,
                    observation_date=date.fromisoformat(
                        raw_observation["date"]
                    ),
                    value=float(raw_value),
                    source=DataSource.FRED,
                    units=metadata.get("units"),
                    frequency=metadata.get("frequency"),
                    vintage_start=(
                        date.fromisoformat(
                            raw_observation["realtime_start"]
                        )
                        if raw_observation.get("realtime_start")
                        else None
                    ),
                    vintage_end=(
                        date.fromisoformat(
                            raw_observation["realtime_end"]
                        )
                        if raw_observation.get("realtime_end")
                        else None
                    ),
                )
            )

        return MarketDataSeries(
            series_id=series_id,
            source=DataSource.FRED,
            title=metadata.get("title"),
            units=metadata.get("units"),
            frequency=metadata.get("frequency"),
            observations=observations,
        )

    def _get_series_metadata(
        self,
        series_id: str,
    ) -> dict:

        payload = self._request(
            "series",
            {"series_id": series_id},
        )

        series = payload.get("seriess", [])

        if not series:
            raise ValueError(
                f"FRED series '{series_id}' was not found."
            )

        return series[0]