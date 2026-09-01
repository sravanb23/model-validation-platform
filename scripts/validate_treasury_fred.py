from model_validation_platform.market_data.providers.fred import (
    FredProvider,
)
from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)
from model_validation_platform.market_data.validation.treasury_fred import (
    TreasuryFredValidator,
)


fred = FredProvider()
treasury = TreasuryProvider()

validator = TreasuryFredValidator(
    fred_provider=fred,
    treasury_provider=treasury,
)

result = validator.compare_tenor(
    tenor="10Y",
    tolerance_bps=2.0,
)

print()
print("Treasury / FRED Cross-Source Validation")
print("=" * 45)

print(f"Date:              {result.comparison_date}")
print(f"Tenor:             {result.field}")

print()
print(f"FRED:              {result.value_a:.3f}%")
print(f"US Treasury:       {result.value_b:.3f}%")

print()
print(
    f"Difference:        "
    f"{result.difference_bps:.3f} bp"
)

print(
    f"Tolerance:         "
    f"{result.tolerance_bps:.3f} bp"
)

print()

if result.passed:
    print("Validation Result: PASS")
else:
    print("Validation Result: FAIL")