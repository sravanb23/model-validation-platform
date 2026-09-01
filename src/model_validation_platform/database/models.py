from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from model_validation_platform.database.connection import (
    Base,
)


class IngestionRunORM(Base):
    """
    Lineage record for one market-data ingestion run.
    """

    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    run_id: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    dataset_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    requested_start: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    requested_end: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    rows_received: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    rows_accepted: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    rows_rejected: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
    )

    yield_curves: Mapped[
        list["YieldCurveORM"]
    ] = relationship(
        back_populates="ingestion_run",
        cascade="all, delete-orphan",
    )

    quality_checks: Mapped[
        list["QualityCheckORM"]
    ] = relationship(
        back_populates="ingestion_run",
        cascade="all, delete-orphan",
    )


class YieldCurveORM(Base):
    """
    Persisted representation of one yield curve.
    """

    __tablename__ = "yield_curves"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    ingestion_run_id: Mapped[int] = mapped_column(
        ForeignKey("ingestion_runs.id"),
        nullable=False,
        index=True,
    )

    curve_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    curve_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )

    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    ingestion_run: Mapped[
        "IngestionRunORM"
    ] = relationship(
        back_populates="yield_curves"
    )

    points: Mapped[
        list["YieldCurvePointORM"]
    ] = relationship(
        back_populates="yield_curve",
        cascade="all, delete-orphan",
    )


class YieldCurvePointORM(Base):
    """
    Persisted tenor/rate point belonging to a yield curve.
    """

    __tablename__ = "yield_curve_points"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    yield_curve_id: Mapped[int] = mapped_column(
        ForeignKey("yield_curves.id"),
        nullable=False,
        index=True,
    )

    tenor: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    tenor_months: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    units: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    yield_curve: Mapped[
        "YieldCurveORM"
    ] = relationship(
        back_populates="points"
    )


class QualityCheckORM(Base):
    """
    Persisted result of one data-quality control.
    """

    __tablename__ = "quality_checks"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    ingestion_run_id: Mapped[int] = mapped_column(
        ForeignKey("ingestion_runs.id"),
        nullable=False,
        index=True,
    )

    check_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    metric: Mapped[Any | None] = mapped_column(
        JSON,
        nullable=True,
    )

    threshold: Mapped[Any | None] = mapped_column(
        JSON,
        nullable=True,
    )

    details: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    ingestion_run: Mapped[
        "IngestionRunORM"
    ] = relationship(
        back_populates="quality_checks"
    )