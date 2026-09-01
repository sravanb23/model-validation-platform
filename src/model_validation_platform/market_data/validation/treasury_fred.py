from datetime import date, timedelta

from pydantic import BaseModel, Field

from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)
from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)
from model_validation_platform.market_data.schemas.market_data import (
    MarketDataSeries,
)
from model_validation_platform.market_data.validation.cross_source import (
    CrossSourceComparison,
    CrossSourceValidator,
)


class YieldCurveValidationResult(BaseModel):
    """
    Validation result for an entire Treasury yield curve against FRED.
    """

    comparison_date: date
    tolerance_bps: float = Field(ge=0)

    comparisons: list[CrossSourceComparison]

    @property
    def tenor_count(self) -> int:
        return len(self.comparisons)

    @property
    def passed_count(self) -> int:
        return sum(
            comparison.passed
            for comparison in self.comparisons
        )

    @property
    def failed_count(self) -> int:
        return self.tenor_count - self.passed_count

    @property
    def overall_passed(self) -> bool:
        return (
            self.tenor_count > 0
            and self.failed_count == 0
        )

    @property
    def max_difference_bps(self) -> float:
        if not self.comparisons:
            return 0.0

        return max(
            comparison.difference_bps
            for comparison in self.comparisons
        )


class TreasuryFredValidator:
    """
    Cross-validates the U.S. Treasury par yield curve
    against corresponding FRED Treasury series.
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

    def _load_fred_series(
        self,
        *,
        target_date: date,
        lookback_days: int,
    ) -> dict[str, MarketDataSeries]:

        start_date = target_date - timedelta(
            days=lookback_days
        )

        series_by_tenor: dict[
            str,
            MarketDataSeries,
        ] = {}

        for (
            tenor,
            series_id,
        ) in self.TENOR_TO_FRED_SERIES.items():

            series = self.fred_provider.get_series(
                series_id=series_id,
                start_date=start_date,
                end_date=target_date,
            )

            if not series.observations:
                raise ValueError(
                    f"No FRED observations found for "
                    f"{series_id} between "
                    f"{start_date} and {target_date}."
                )

            series_by_tenor[tenor] = series

        return series_by_tenor

    def _find_latest_common_date(
        self,
        *,
        series_by_tenor: dict[
            str,
            MarketDataSeries,
        ],
        target_date: date,
    ) -> date:

        fred_date_sets = []

        for series in series_by_tenor.values():

            dates = {
                observation.observation_date
                for observation in series.observations
                if observation.observation_date
                <= target_date
            }

            fred_date_sets.append(dates)

        if not fred_date_sets:
            raise ValueError(
                "No FRED series were available "
                "for curve validation."
            )

        common_fred_dates = set.intersection(
            *fred_date_sets
        )

        if not common_fred_dates:
            raise ValueError(
                "No common observation date exists "
                "across the configured FRED series."
            )

        for candidate_date in sorted(
            common_fred_dates,
            reverse=True,
        ):

            treasury_curve = (
                self.treasury_provider.get_curve(
                    as_of_date=candidate_date
                )
            )

            # TreasuryProvider may fall back to
            # the prior business day.
            #
            # Curve validation requires exact
            # temporal alignment.
            if (
                treasury_curve.curve_date
                == candidate_date
            ):
                return candidate_date

        raise ValueError(
            "No exact common Treasury/FRED "
            "curve date was found."
        )

    @staticmethod
    def _get_observation_value(
        series: MarketDataSeries,
        observation_date: date,
    ) -> float:

        for observation in series.observations:

            if (
                observation.observation_date
                == observation_date
            ):
                return observation.value

        raise ValueError(
            f"No observation found for "
            f"{series.series_id} on "
            f"{observation_date}."
        )

    def compare_tenor(
        self,
        tenor: str,
        as_of_date: date | None = None,
        tolerance_bps: float = 2.0,
        lookback_days: int = 10,
    ) -> CrossSourceComparison:

        if tenor not in self.TENOR_TO_FRED_SERIES:
            raise ValueError(
                f"No FRED mapping configured "
                f"for tenor '{tenor}'."
            )

        target_date = as_of_date or date.today()

        series_id = (
            self.TENOR_TO_FRED_SERIES[tenor]
        )

        fred_series = (
            self.fred_provider.get_series(
                series_id=series_id,
                start_date=(
                    target_date
                    - timedelta(days=lookback_days)
                ),
                end_date=target_date,
            )
        )

        if not fred_series.observations:
            raise ValueError(
                f"No FRED observations found "
                f"for {series_id}."
            )

        fred_observations = sorted(
            fred_series.observations,
            key=lambda observation:
                observation.observation_date,
            reverse=True,
        )

        for fred_observation in fred_observations:

            comparison_date = (
                fred_observation.observation_date
            )

            treasury_curve = (
                self.treasury_provider.get_curve(
                    as_of_date=comparison_date
                )
            )

            if (
                treasury_curve.curve_date
                != comparison_date
            ):
                continue

            treasury_rate = (
                treasury_curve.get_rate(tenor)
            )

            return (
                CrossSourceValidator.compare_rates(
                    field=tenor,
                    comparison_date=comparison_date,
                    source_a="FRED",
                    source_b="US_TREASURY",
                    value_a=fred_observation.value,
                    value_b=treasury_rate,
                    tolerance_bps=tolerance_bps,
                )
            )

        raise ValueError(
            f"No common Treasury/FRED "
            f"observation date found for "
            f"{tenor}."
        )

    def compare_curve(
        self,
        as_of_date: date | None = None,
        tolerance_bps: float = 2.0,
        lookback_days: int = 10,
    ) -> YieldCurveValidationResult:
        """
        Compare all supported Treasury tenors
        against FRED on one exact common date.
        """

        target_date = as_of_date or date.today()

        series_by_tenor = self._load_fred_series(
            target_date=target_date,
            lookback_days=lookback_days,
        )

        comparison_date = (
            self._find_latest_common_date(
                series_by_tenor=series_by_tenor,
                target_date=target_date,
            )
        )

        treasury_curve = (
            self.treasury_provider.get_curve(
                as_of_date=comparison_date
            )
        )

        comparisons: list[
            CrossSourceComparison
        ] = []

        for tenor in self.TENOR_TO_FRED_SERIES:

            fred_value = (
                self._get_observation_value(
                    series_by_tenor[tenor],
                    comparison_date,
                )
            )

            treasury_value = (
                treasury_curve.get_rate(tenor)
            )

            comparison = (
                CrossSourceValidator.compare_rates(
                    field=tenor,
                    comparison_date=comparison_date,
                    source_a="FRED",
                    source_b="US_TREASURY",
                    value_a=fred_value,
                    value_b=treasury_value,
                    tolerance_bps=tolerance_bps,
                )
            )

            comparisons.append(comparison)

        return YieldCurveValidationResult(
            comparison_date=comparison_date,
            tolerance_bps=tolerance_bps,
            comparisons=comparisons,
        )