from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)


provider = TreasuryProvider()

curve = provider.get_curve()

print()
print("Curve:", curve.curve_id)
print("Date:", curve.curve_date)
print("Source:", curve.source)
print("Number of points:", curve.point_count)

print()
print("Yield Curve")
print("-" * 30)

for point in curve.points:
    print(
        f"{point.tenor:>4} : "
        f"{point.rate:.3f}%"
    )