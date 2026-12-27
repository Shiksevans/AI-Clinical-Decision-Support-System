import uuid

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ClinicalObservation(Base):
    """Clinical observations recorded for a patient."""

    __tablename__ = "clinical_observations"

    __table_args__ = (

        CheckConstraint(
            "heart_rate >= 0",
            name="ck_observation_heart_rate",
        ),

        CheckConstraint(
            "respiratory_rate >= 0",
            name="ck_observation_respiratory_rate",
        ),

        CheckConstraint(
            "oxygen_saturation BETWEEN 0 AND 100",
            name="ck_observation_oxygen_saturation",
        ),

        CheckConstraint(
            "systolic_bp >= 0",
            name="ck_observation_systolic_bp",
        ),

        CheckConstraint(
            "diastolic_bp >= 0",
            name="ck_observation_diastolic_bp",
        ),

        CheckConstraint(
            "systolic_bp >= diastolic_bp",
            name="ck_observation_bp_relationship",
        ),

        CheckConstraint(
            "temperature_c > 0 AND temperature_c < 100",
            name="ck_observation_temperature",
        ),

        CheckConstraint(
            "consciousness IN ('A', 'C', 'V', 'P', 'U')",
            name="ck_observation_consciousness",
        ),

        Index(
            "ix_observations_patient_recorded_at",
            "patient_id",
            "recorded_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "patients.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    heart_rate: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    respiratory_rate: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    oxygen_saturation: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    systolic_bp: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    diastolic_bp: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    temperature_c: Mapped[Decimal] = mapped_column(
        Numeric(4, 1),
        nullable=False,
    )

    supplemental_oxygen: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    consciousness: Mapped[str] = mapped_column(
        String(1),
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @property
    def blood_pressure(self) -> str:
        """Return formatted blood pressure."""

        return f"{self.systolic_bp}/{self.diastolic_bp}"

    def __repr__(self) -> str:
        return f"<ClinicalObservation id={self.id}>"