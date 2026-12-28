"""WardLight AI assessment database model."""

import uuid

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
    Uuid,
    func,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.database import Base


class AIAssessment(Base):
    """Historical synthetic machine learning assessment."""

    __tablename__ = "ai_assessments"

    __table_args__ = (

        # Prevent duplicate assessments for the same
        # observation and model version.
        UniqueConstraint(
            "observation_id",
            "model_version",
            name="uq_ai_observation_model_version",
        ),

        # Validate anomaly scores.
        CheckConstraint(
            "anomaly_score >= 0 AND anomaly_score <= 1",
            name="ck_ai_anomaly_score_range",
        ),

        # Validate decision thresholds.
        CheckConstraint(
            "threshold >= 0 AND threshold <= 1",
            name="ck_ai_threshold_range",
        ),

        # Require model version information.
        CheckConstraint(
            "length(trim(model_version)) > 0",
            name="ck_ai_model_version_required",
        ),

        # Require algorithm information.
        CheckConstraint(
            "length(trim(algorithm)) > 0",
            name="ck_ai_algorithm_required",
        ),

        # Restrict records to simulation mode.
        CheckConstraint(
            "simulation_only = true",
            name="ck_ai_simulation_only",
        ),

        # Support historical queries.
        Index(
            "ix_ai_assessments_created_at",
            "created_at",
        ),

        Index(
            "ix_ai_assessments_flagged_created",
            "flagged",
            "created_at",
        ),
    )

    # --------------------------------------------------
    # Primary identifier
    # --------------------------------------------------

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # --------------------------------------------------
    # Observation relationship
    # --------------------------------------------------

    observation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "clinical_observations.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    observation = relationship(
        "ClinicalObservation",
        lazy="select",
    )

    # --------------------------------------------------
    # Model identification
    # --------------------------------------------------

    model_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    algorithm: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="IsolationForest",
    )

    # --------------------------------------------------
    # Machine learning assessment
    # --------------------------------------------------

    anomaly_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    threshold: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # Automatically calculate the model decision.
    flagged: Mapped[bool] = mapped_column(
        Boolean,
        Computed(
            "anomaly_score > threshold",
            persisted=True,
        ),
        nullable=False,
    )

    # --------------------------------------------------
    # Explainable AI information
    # --------------------------------------------------

    feature_effects: Mapped[list[dict]] = mapped_column(
        JSON(none_as_null=True),
        nullable=False,
    )

    input_snapshot: Mapped[dict] = mapped_column(
        JSON(none_as_null=True),
        nullable=False,
    )

    # --------------------------------------------------
    # Simulation safeguards
    # --------------------------------------------------

    simulation_only: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    # --------------------------------------------------
    # Audit timestamp
    # --------------------------------------------------

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # --------------------------------------------------
    # Computed convenience properties
    # --------------------------------------------------

    @property
    def score_difference(self) -> float:

        return self.anomaly_score - self.threshold

    @property
    def assessment_status(self) -> str:

        if self.anomaly_score > self.threshold:
            return "FLAGGED"

        return "UNFLAGGED"

    @property
    def top_feature(self) -> str | None:

        if not self.feature_effects:
            return None

        return self.feature_effects[0].get(
            "feature"
        )

    # --------------------------------------------------
    # Developer representation
    # --------------------------------------------------

    def __repr__(self) -> str:

        return (
            f"AIAssessment("
            f"id={self.id!r}, "
            f"observation_id={self.observation_id!r}, "
            f"model_version={self.model_version!r}, "
            f"anomaly_score={self.anomaly_score!r}, "
            f"flagged={self.flagged!r}"
            f")"
        )