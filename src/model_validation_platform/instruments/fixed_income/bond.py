from calendar import monthrange
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class CashFlow(BaseModel):
    """
    One contractual bond cash flow.
    """

    payment_date: date

    coupon_amount: float = 0.0
    principal_amount: float = 0.0

    @property
    def total_amount(self) -> float:
        return (
            self.coupon_amount
            + self.principal_amount
        )


class FixedRateBond(BaseModel):
    """
    Plain-vanilla fixed-rate bond.

    Version 1 assumptions:
    - regular coupon schedule
    - no embedded options
    - no default risk
    - no ex-coupon treatment
    - no accrued-interest calculation yet
    """

    instrument_id: str = Field(
        min_length=1
    )

    face_value: float = Field(
        gt=0
    )

    coupon_rate: float = Field(
        ge=0
    )

    issue_date: date
    maturity_date: date

    coupon_frequency: Literal[
        1,
        2,
        4,
    ] = 2

    currency: str = "USD"

    @model_validator(mode="after")
    def validate_dates(
        self,
    ) -> "FixedRateBond":

        if (
            self.maturity_date
            <= self.issue_date
        ):
            raise ValueError(
                "Maturity date must be after "
                "issue date."
            )

        return self

    @staticmethod
    def _is_month_end(
        value: date,
    ) -> bool:
        return (
            value.day
            == monthrange(
                value.year,
                value.month,
            )[1]
        )


    @staticmethod
    def _shift_months(
        value: date,
        months: int,
        preserve_end_of_month: bool = False,
    ) -> date:

        total_months = (
            value.year * 12
            + value.month
            - 1
            + months
        )

        year = total_months // 12

        month = (
            total_months % 12
        ) + 1

        last_day = monthrange(
            year,
            month,
        )[1]

        if preserve_end_of_month:
            day = last_day
        else:
            day = min(
                value.day,
                last_day,
            )

        return date(
            year,
            month,
            day,
        )
    def coupon_dates(
        self,
    ) -> list[date]:

        months_per_coupon = (
            12 // self.coupon_frequency
        )

        payment_dates: list[date] = []

        current_date = self.maturity_date

        preserve_end_of_month = (
            self._is_month_end(
                self.maturity_date
            )
        )

        while current_date > self.issue_date:

            payment_dates.append(
                current_date
            )

            current_date = (
                self._shift_months(
                    current_date,
                    -months_per_coupon,
                    preserve_end_of_month=(
                        preserve_end_of_month
                    ),
                )
            )

        return sorted(
            payment_dates
        )
    def cash_flows(
        self,
        valuation_date: date,
    ) -> list[CashFlow]:
        """
        Generate remaining contractual cash flows
        strictly after the valuation date.
        """

        coupon_amount = (
            self.face_value
            * self.coupon_rate
            / self.coupon_frequency
        )

        flows: list[CashFlow] = []

        for payment_date in (
            self.coupon_dates()
        ):

            if (
                payment_date
                <= valuation_date
            ):
                continue

            principal_amount = (
                self.face_value
                if (
                    payment_date
                    == self.maturity_date
                )
                else 0.0
            )

            flows.append(
                CashFlow(
                    payment_date=payment_date,
                    coupon_amount=coupon_amount,
                    principal_amount=principal_amount,
                )
            )

        return flows