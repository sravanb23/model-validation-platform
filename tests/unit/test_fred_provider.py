from datetime import date
from unittest.mock import Mock, patch

from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)


@patch(
    "model_validation_platform.market_data.providers.fred.requests.get"
)
def test_fred_provider_get_series(mock_get):

    metadata_response = Mock()
    metadata_response.raise_for_status.return_value = None
    metadata_response.json.return_value = {
        "seriess": [
            {
                "id": "DGS10",
                "title": "Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity",
                "units": "Percent",
                "frequency": "Daily",
            }
        ]
    }

    observations_response = Mock()
    observations_response.raise_for_status.return_value = None
    observations_response.json.return_value = {
        "observations": [
            {
                "date": "2026-08-27",
                "value": "4.20",
                "realtime_start": "2026-08-27",
                "realtime_end": "2026-08-27",
            },
            {
                "date": "2026-08-28",
                "value": ".",
                "realtime_start": "2026-08-28",
                "realtime_end": "2026-08-28",
            },
            {
                "date": "2026-08-29",
                "value": "4.25",
                "realtime_start": "2026-08-29",
                "realtime_end": "2026-08-29",
            },
        ]
    }

    mock_get.side_effect = [
        metadata_response,
        observations_response,
    ]

    provider = FredProvider(
        api_key="fake-test-key"
    )

    result = provider.get_series(
        series_id="DGS10",
        start_date=date(2026, 8, 27),
        end_date=date(2026, 8, 29),
    )

    assert result.series_id == "DGS10"
    assert result.units == "Percent"
    assert result.frequency == "Daily"

    assert result.observation_count == 2

    assert result.observations[0].value == 4.20
    assert result.observations[1].value == 4.25