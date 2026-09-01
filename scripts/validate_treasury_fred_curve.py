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

result = validator.compare_curve(
    tolerance_bps=2.0,
)

print()
print("TREASURY / FRED YIELD CURVE VALIDATION")
print("=" * 73)

print(
    f"Comparison Date: {result.comparison_date}"
)
print(
    f"Tolerance:       "
    f"{result.tolerance_bps:.2f} bp"
)

print()
print(
    f"{'Tenor':<8}"
    f"{'FRED':>12}"
    f"{'Treasury':>12}"
    f"{'Diff (bp)':>12}"
    f"{'Status':>12}"
)

print("-" * 56)

for comparison in result.comparisons:

    status = (
        "PASS"
        if comparison.passed
        else "FAIL"
    )

    print(
        f"{comparison.field:<8}"
        f"{comparison.value_a:>11.3f}%"
        f"{comparison.value_b:>11.3f}%"
        f"{comparison.difference_bps:>12.3f}"
        f"{status:>12}"
    )

print("-" * 56)

print()
print(
    f"Tenors Tested:        "
    f"{result.tenor_count}"
)

print(
    f"Passed:               "
    f"{result.passed_count}"
)

print(
    f"Failed:               "
    f"{result.failed_count}"
)

print(
    f"Maximum Difference:   "
    f"{result.max_difference_bps:.3f} bp"
)

print()

overall_status = (
    "PASS"
    if result.overall_passed
    else "FAIL"
)

print(
    f"OVERALL VALIDATION:   "
    f"{overall_status}"
)