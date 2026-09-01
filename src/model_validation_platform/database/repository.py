from datetime import date
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from model_validation_platform.database.models import (
    IngestionRunORM,
    QualityCheckORM,
    YieldCurveORM,
    YieldCurvePointORM,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)
from model_validation_platform.market_data.validation.quality import (
    DataQualityReport,
)


class MarketDataRepository:
    """
    Persistence interface for normalized market data,
    ingestion lineage, and quality-control results.
    """

    def __init__(
        self,
        session: Session,
    ):
        self.session = session

    def save_yield_curve_run(
        self,
        *,
        provider: str,
        curve: YieldCurve,
        quality_report: DataQualityReport,
        requested_start: date | None = None,
        requested_end: date | None = None,
    ) -> str:
        """
        Persist one complete yield-curve ingestion transaction.
        """

        run_id = uuid4().hex

        ingestion = IngestionRunORM(
            run_id=run_id,
            provider=provider,
            dataset_id=curve.curve_id,
            requested_start=requested_start,
            requested_end=requested_end,
            rows_received=curve.point_count,
            rows_accepted=curve.point_count,
            rows_rejected=0,
            status=(
                "COMPLETED"
                if quality_report.overall_passed
                else "COMPLETED_WITH_QUALITY_FAILURE"
            ),
        )

        try:
            self.session.add(ingestion)

            # Obtain the database-generated primary key.
            self.session.flush()

            curve_record = YieldCurveORM(
                ingestion_run_id=ingestion.id,
                curve_id=curve.curve_id,
                curve_date=curve.curve_date,
                source=curve.source.value,
                retrieved_at=curve.retrieved_at,
            )

            self.session.add(curve_record)
            self.session.flush()

            for point in curve.points:

                self.session.add(
                    YieldCurvePointORM(
                        yield_curve_id=curve_record.id,
                        tenor=point.tenor,
                        tenor_months=point.tenor_months,
                        rate=point.rate,
                        units=point.units,
                    )
                )

            for check in quality_report.checks:

                self.session.add(
                    QualityCheckORM(
                        ingestion_run_id=ingestion.id,
                        check_name=check.check_name,
                        status=check.status.value,
                        message=check.message,
                        metric=check.metric,
                        threshold=check.threshold,
                        details=check.details,
                    )
                )

            self.session.commit()

        except Exception:
            self.session.rollback()
            raise

        return run_id

    def get_latest_yield_curve(
        self,
        *,
        curve_id: str,
        source: DataSource,
    ) -> YieldCurve | None:
        """
        Retrieve the newest persisted curve for a source.
        """

        statement = (
            select(YieldCurveORM)
            .where(
                YieldCurveORM.curve_id == curve_id,
                YieldCurveORM.source == source.value,
            )
            .order_by(
                YieldCurveORM.curve_date.desc(),
                YieldCurveORM.id.desc(),
            )
            .limit(1)
        )

        record = self.session.scalar(
            statement
        )

        if record is None:
            return None

        points = sorted(
            record.points,
            key=lambda point:
                point.tenor_months,
        )

        return YieldCurve(
            curve_id=record.curve_id,
            curve_date=record.curve_date,
            source=DataSource(record.source),
            retrieved_at=record.retrieved_at,
            points=[
                YieldCurvePoint(
                    tenor=point.tenor,
                    tenor_months=point.tenor_months,
                    rate=point.rate,
                    units=point.units,
                )
                for point in points
            ],
        )

    def get_ingestion_run(
        self,
        run_id: str,
    ) -> IngestionRunORM | None:

        statement = (
            select(IngestionRunORM)
            .where(
                IngestionRunORM.run_id
                == run_id
            )
        )

        return self.session.scalar(
            statement
        )