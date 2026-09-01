from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from model_validation_platform.database.connection import (
    Base,
)
from model_validation_platform.database.repository import (
    MarketDataRepository,
)
from model_validation_platform.market_data.schemas.market_data import (
    DataSource,
)
from model_validation_platform.market_data.schemas.yield_curve import (
    YieldCurve,
    YieldCurvePoint,
)
from model_validation_platform.market_data.validation.quality import (
    DataQualityCheckResult,
    DataQualityReport,
    QualityStatus,
)


def test_save_and_retrieve_yield_curve():

    engine = create_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(
        engine
    )

    TestSession = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    session = TestSession()

    try:

        curve = YieldCurve(
            curve_id="UST_PAR_YIELD_CURVE",
            curve_date=date(2026, 8, 31),
            source=DataSource.US_TREASURY,
            points=[
                YieldCurvePoint(
                    tenor="2Y",
                    tenor_months=24,
                    rate=4.34,
                ),
                YieldCurvePoint(
                    tenor="10Y",
                    tenor_months=120,
                    rate=4.75,
                ),
            ],
        )

        quality_report = DataQualityReport(
            dataset_id=curve.curve_id,
            as_of_date=curve.curve_date,
            checks=[
                DataQualityCheckResult(
                    check_name="Test Control",
                    status=QualityStatus.PASS,
                    message="Test passed.",
                )
            ],
        )

        repository = MarketDataRepository(
            session
        )

        run_id = (
            repository.save_yield_curve_run(
                provider="US_TREASURY",
                curve=curve,
                quality_report=quality_report,
                requested_end=curve.curve_date,
            )
        )

        assert run_id

        ingestion = (
            repository.get_ingestion_run(
                run_id
            )
        )

        assert ingestion is not None
        assert ingestion.provider == "US_TREASURY"
        assert ingestion.rows_received == 2
        assert ingestion.rows_accepted == 2
        assert ingestion.status == "COMPLETED"

        stored_curve = (
            repository.get_latest_yield_curve(
                curve_id="UST_PAR_YIELD_CURVE",
                source=DataSource.US_TREASURY,
            )
        )

        assert stored_curve is not None

        assert (
            stored_curve.curve_date
            == date(2026, 8, 31)
        )

        assert stored_curve.point_count == 2

        assert (
            stored_curve.get_rate("10Y")
            == 4.75
        )

    finally:
        session.close()