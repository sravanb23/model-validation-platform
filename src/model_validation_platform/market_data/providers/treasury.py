from datetime import date, timedelta

import requests
from lxml import etree

from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)


class TreasuryProvider:
    """
    Provider for the U.S. Treasury daily par yield curve.
    """

    BASE_URL = (
        "https://home.treasury.gov/"
        "resource-center/data-chart-center/"
        "interest-rates/pages/xml"
    )

    NAMESPACES = {
        "a": "http://www.w3.org/2005/Atom",
        "d": "http://schemas.microsoft.com/ado/2007/08/dataservices",
        "m": (
            "http://schemas.microsoft.com/"
            "ado/2007/08/dataservices/metadata"
        ),
    }

    TENORS = {
        "BC_1MONTH": ("1M", 1),
        "BC_2MONTH": ("2M", 2),
        "BC_3MONTH": ("3M", 3),
        "BC_4MONTH": ("4M", 4),
        "BC_6MONTH": ("6M", 6),
        "BC_1YEAR": ("1Y", 12),
        "BC_2YEAR": ("2Y", 24),
        "BC_3YEAR": ("3Y", 36),
        "BC_5YEAR": ("5Y", 60),
        "BC_7YEAR": ("7Y", 84),
        "BC_10YEAR": ("10Y", 120),
        "BC_20YEAR": ("20Y", 240),
        "BC_30YEAR": ("30Y", 360),
    }

    def __init__(self, timeout: int = 30):
        self.timeout = timeout

    def _fetch_month(
        self,
        year_month: str,
    ) -> list[YieldCurve]:

        response = requests.get(
            self.BASE_URL,
            params={
                "data": "daily_treasury_yield_curve",
                "field_tdr_date_value_month": year_month,
            },
            timeout=self.timeout,
        )

        response.raise_for_status()

        root = etree.fromstring(response.content)

        curves: list[YieldCurve] = []

        entries = root.findall(
            "a:entry",
            namespaces=self.NAMESPACES,
        )

        for entry in entries:

            properties = entry.find(
                ".//m:properties",
                namespaces=self.NAMESPACES,
            )

            if properties is None:
                continue

            date_element = properties.find(
                "d:NEW_DATE",
                namespaces=self.NAMESPACES,
            )

            if (
                date_element is None
                or date_element.text is None
            ):
                continue

            date_text = date_element.text.strip()
            curve_date = date.fromisoformat(date_text[:10])

            points: list[YieldCurvePoint] = []

            for xml_field, (
                tenor,
                tenor_months,
            ) in self.TENORS.items():

                element = properties.find(
                    f"d:{xml_field}",
                    namespaces=self.NAMESPACES,
                )

                if element is None or element.text is None:
                    continue
                
                rate_text = element.text.strip()
                if not rate_text:
                    continue

                try:
                    rate = float(rate_text)
                except ValueError:
                    continue

                points.append(
                    YieldCurvePoint(
                        tenor=tenor,
                        tenor_months=tenor_months,
                        rate=rate,
                        units="Percent",
                    )
                )

            curves.append(
                YieldCurve(
                    curve_id="UST_PAR_YIELD_CURVE",
                    curve_date=curve_date,
                    source=DataSource.US_TREASURY,
                    points=points,
                )
            )

        return curves

    def get_curve(
        self,
        as_of_date: date | None = None,
    ) -> YieldCurve:
        """
        Return the latest Treasury curve available on or before
        the requested date.
        """

        target_date = as_of_date or date.today()

        current_month = target_date.strftime("%Y%m")

        curves = self._fetch_month(current_month)

        eligible = [
            curve
            for curve in curves
            if curve.curve_date <= target_date
        ]

        if eligible:
            return max(
                eligible,
                key=lambda curve: curve.curve_date,
            )

        # Handles weekends/month boundaries such as:
        #
        # target = September 1
        # latest market date = August 31
        previous_month_date = (
            target_date.replace(day=1)
            - timedelta(days=1)
        )

        previous_month = previous_month_date.strftime(
            "%Y%m"
        )

        curves = self._fetch_month(previous_month)

        eligible = [
            curve
            for curve in curves
            if curve.curve_date <= target_date
        ]

        if not eligible:
            raise ValueError(
                "No Treasury yield curve was available "
                f"on or before {target_date}."
            )

        return max(
            eligible,
            key=lambda curve: curve.curve_date,
        )
