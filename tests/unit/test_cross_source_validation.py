from datetime import date
import pytest

from model_validation_platform.market_data.validation.cross_source import (
    CrossSourceValidator,
)


def test_cross_source_rate_comparison_passes():

    result = CrossSourceValidator.compare_rates(
        field="10Y",
        comparison_date=date(2026, 8, 31),
        source_a="FRED",
        source_b="US_TREASURY",
        value_a=4.75,
        value_b=4.74,
        tolerance_bps=2.0,
    )

    assert result.absolute_difference == pytest.approx(0.01)
    assert result.difference_bps == pytest.approx(1.0)
    assert result.passed is True


def test_cross_source_rate_comparison_fails():

    result = CrossSourceValidator.compare_rates(
        field="10Y",
        comparison_date=date(2026, 8, 31),
        source_a="FRED",
        source_b="US_TREASURY",
        value_a=4.75,
        value_b=4.70,
        tolerance_bps=2.0,
    )

    assert round(result.difference_bps, 6) == 5.0
    assert result.passed is False