from datetime import date

from pydantic import BaseModel, Field


class CrossSourceComparison(BaseModel):
    """
    Result of comparing the same market-data observation
    across two independent sources.
    """

    field: str

    comparison_date: date

    source_a: str
    source_b: str

    value_a: float
    value_b: float

    absolute_difference: float
    difference_bps: float

    tolerance_bps: float = Field(ge=0)

    passed: bool


class CrossSourceValidator:
    """
    Performs tolerance-based comparisons between
    independent market-data sources.
    """

    @staticmethod
    def compare_rates(
        *,
        field: str,
        comparison_date: date,
        source_a: str,
        source_b: str,
        value_a: float,
        value_b: float,
        tolerance_bps: float,
    ) -> CrossSourceComparison:

        absolute_difference = abs(value_a - value_b)

        difference_bps = absolute_difference * 100

        return CrossSourceComparison(
            field=field,
            comparison_date=comparison_date,
            source_a=source_a,
            source_b=source_b,
            value_a=value_a,
            value_b=value_b,
            absolute_difference=absolute_difference,
            difference_bps=difference_bps,
            tolerance_bps=tolerance_bps,
            passed=difference_bps <= tolerance_bps,
        )