import uuid

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ClinicalAlert(Base):
    """Explainable alert generated from an observation."""

    __tablename__ = "clinical_alerts"

    __table_args__ = (

        CheckConstraint(
            "severity IN "
            "('LOW', 'MODERATE', 'HIGH', 'CRITICAL')",
            name="ck_alert_severity",
        ),

        CheckConstraint(
            "status IN "
            "('OPEN', 'ACKNOWLEDGED')",
            name="ck_alert_status",
        ),

        CheckConstraint(
            "length(trim(rule_code)) > 0",
            name="ck_alert_rule_code",
        ),

        CheckConstraint(
            "length(trim(rule_version)) > 0",
            name="ck_alert_rule_version",
        ),

        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_alert_title",
        ),

        CheckConstraint(
            "length(trim(explanation)) > 0",
            name="ck_alert_explanation",
        ),

        CheckConstraint(
            "length(trim(trigger_condition)) > 0",
            name="ck_alert_trigger_condition",
        ),

        CheckConstraint(
            "length(trim(reference_source)) > 0",
            name="ck_alert_reference_source",
        ),

        CheckConstraint(
            """
            (
                status = 'OPEN'
                AND acknowledged_at IS NULL
                AND acknowledged_by IS NULL
            )
            OR
            (
                status = 'ACKNOWLEDGED'
                AND acknowledged_at IS NOT NULL
                AND acknowledged_by IS NOT NULL
                AND length(trim(acknowledged_by)) > 0
            )
            """,
            name="ck_alert_acknowledgement",
        ),

        CheckConstraint(
            "acknowledged_at IS NULL "
            "OR acknowledged_at >= created_at",
            name="ck_alert_acknowledgement_time",
        ),

        UniqueConstraint(
            "observation_id",
            "rule_code",
            "rule_version",
            name="uq_alert_observation_rule",
        ),

        Index(
            "ix_alert_status_severity",
            "status",
            "severity",
        ),

        Index(
            "ix_alert_created_at",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    observation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "clinical_observations.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    rule_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    rule_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    measurement: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    measured_value: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    unit: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    trigger_condition: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    explanation: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    reference_source: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPEN",
        server_default="OPEN",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    acknowledged_by: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    @property
    def is_acknowledged(self) -> bool:
        """Return whether the alert has been reviewed."""

        return self.status == "ACKNOWLEDGED"

    def __repr__(self) -> str:

        return (
            f"<ClinicalAlert "
            f"id={self.id} "
            f"severity={self.severity} "
            f"status={self.status}>"
        )