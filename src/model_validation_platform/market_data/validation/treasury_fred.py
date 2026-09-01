from datetime import date, timedelta

from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)
from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)
from model_validation_platform.market_data.validation.cross_source import (
    CrossSourceComparison,
    CrossSourceValidator,
)


class TreasuryFredValidator:
    """
    Cross-validates Treasury curve observations
    against corresponding FRED series.
    """

    TENOR_TO_FRED_SERIES = {
        "1M": "DGS1MO",
        "3M": "DGS3MO",
        "6M": "DGS6MO",
        "1Y": "DGS1",
        "2Y": "DGS2",
        "3Y": "DGS3",
        "5Y": "DGS5",
        "7Y": "DGS7",
        "10Y": "DGS10",
        "20Y": "DGS20",
        "30Y": "DGS30",
    }

    def __init__(
        self,
        fred_provider: FredProvider,
        treasury_provider: TreasuryProvider,
    ):
        self.fred_provider = fred_provider
        self.treasury_provider = treasury_provider

    def compare_tenor(
        self,
        tenor: str,
        as_of_date: date | None = None,
        tolerance_bps: float = 2.0,
        lookback_days: int = 10,
    ) -> CrossSourceComparison:

        if tenor not in self.TENOR_TO_FRED_SERIES:
            raise ValueError(
                f"No FRED mapping configured for tenor '{tenor}'."
            )

        target_date = as_of_date or date.today()

        fred_series_id = self.TENOR_TO_FRED_SERIES[tenor]

        # Pull a short window from FRED rather than assuming that
        # today's Treasury observation has already propagated to FRED.
        fred_series = self.fred_provider.get_series(
            series_id=fred_series_id,
            start_date=target_date - timedelta(days=lookback_days),
            end_date=target_date,
        )

        if not fred_series.observations:
            raise ValueError(
                f"No FRED observations found for {fred_series_id} "
                f"between {target_date - timedelta(days=lookback_days)} "
                f"and {target_date}."
            )

        # Work backward from newest FRED observation until we find
        # an exact matching Treasury curve date.
        fred_observations = sorted(
            fred_series.observations,
            key=lambda observation: observation.observation_date,
            reverse=True,
        )

        for fred_observation in fred_observations:

            comparison_date = fred_observation.observation_date

            treasury_curve = self.treasury_provider.get_curve(
                as_of_date=comparison_date
            )

            # get_curve() can fall back to an earlier business day.
            # For cross-source validation we require exact date alignment.
            if treasury_curve.curve_date != comparison_date:
                continue

            treasury_rate = treasury_curve.get_rate(tenor)

            return CrossSourceValidator.compare_rates(
                field=tenor,
                comparison_date=comparison_date,
                source_a="FRED",
                source_b="US_TREASURY",
                value_a=fred_observation.value,
                value_b=treasury_rate,
                tolerance_bps=tolerance_bps,
            )

        raise ValueError(
            f"No common Treasury/FRED observation date found for "
            f"{tenor} within the last {lookback_days} days "
            f"ending {target_date}."
        )