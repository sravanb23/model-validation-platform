from datetime import date
from unittest.mock import Mock, patch

from model_validation_platform.market_data.providers.treasury import (
    TreasuryProvider,
)


SAMPLE_XML = b"""
<feed
    xmlns="http://www.w3.org/2005/Atom"
    xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
    xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">

    <entry>
        <content type="application/xml">
            <m:properties>

                <d:NEW_DATE>
                    2026-08-27T00:00:00
                </d:NEW_DATE>

                <d:BC_1MONTH>4.00</d:BC_1MONTH>
                <d:BC_2YEAR>4.10</d:BC_2YEAR>
                <d:BC_10YEAR>4.25</d:BC_10YEAR>
                <d:BC_30YEAR>4.90</d:BC_30YEAR>

            </m:properties>
        </content>
    </entry>

    <entry>
        <content type="application/xml">
            <m:properties>

                <d:NEW_DATE>
                    2026-08-28T00:00:00
                </d:NEW_DATE>

                <d:BC_1MONTH>4.01</d:BC_1MONTH>
                <d:BC_2YEAR>4.11</d:BC_2YEAR>
                <d:BC_10YEAR>4.26</d:BC_10YEAR>
                <d:BC_30YEAR>4.91</d:BC_30YEAR>

            </m:properties>
        </content>
    </entry>

</feed>
"""


@patch(
    "model_validation_platform.market_data.providers."
    "treasury.requests.get"
)
def test_treasury_provider(mock_get):

    response = Mock()
    response.raise_for_status.return_value = None
    response.content = SAMPLE_XML

    mock_get.return_value = response

    provider = TreasuryProvider()

    curve = provider.get_curve(
        as_of_date=date(2026, 8, 30)
    )

    assert curve.curve_date == date(2026, 8, 28)

    assert curve.source.value == "US_TREASURY"

    assert curve.get_rate("2Y") == 4.11
    assert curve.get_rate("10Y") == 4.26
    assert curve.get_rate("30Y") == 4.91

@patch("model_validation_platform.market_data.providers.treasury.requests.get")
def test_treasury_provider_parses_all_13_tenors(mock_get):
    """Backs the README's 13-tenor (1M-30Y) coverage figure."""

    tenor_fields = "".join(
        f"<d:{field}>{4.0 + i / 100:.2f}</d:{field}>"
        for i, field in enumerate(TreasuryProvider.TENORS)
    )

    xml = f"""<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
          xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
        <entry>
            <content type="application/xml">
                <m:properties>
                    <d:NEW_DATE>2026-08-28T00:00:00</d:NEW_DATE>
                    {tenor_fields}
                </m:properties>
            </content>
        </entry>
    </feed>
    """.encode()

    response = Mock()
    response.content = xml
    response.raise_for_status.return_value = None
    mock_get.return_value = response

    curve = TreasuryProvider().get_curve(date(2026, 8, 28))

    assert [point.tenor for point in curve.points] == [
        "1M", "2M", "3M", "4M", "6M", "1Y", "2Y",
        "3Y", "5Y", "7Y", "10Y", "20Y", "30Y",
    ]
    assert curve.get_rate("30Y") == 4.12
