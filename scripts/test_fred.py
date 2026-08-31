from datetime import date

from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)


provider = FredProvider()

series = provider.get_series(
    series_id="DGS10",
    start_date=date(2026, 8, 1),
)

print()
print("Series:", series.series_id)
print("Title:", series.title)
print("Units:", series.units)
print("Frequency:", series.frequency)
print("Observations:", series.observation_count)

print()
print("Latest observations:")

for observation in series.observations[-5:]:
    print(
        observation.observation_date,
        observation.value,
        observation.units,
    )