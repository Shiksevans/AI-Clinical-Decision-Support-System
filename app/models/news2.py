import uuid

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NEWS2Assessment(Base):
    """
    Historical NEWS2 assessment for a synthetic
    clinical observation.
    """

    __tablename__ = "news2_assessments"

    __table_args__ = (

        CheckConstraint(
            "oxygen_scale IN (1, 2)",
            name="ck_news2_oxygen_scale",
        ),

        CheckConstraint(
            "oxygen_scale = 1 OR scale2_confirmed = TRUE",
            name="ck_news2_scale2_confirmation",
        ),

        CheckConstraint(
            "age_at_assessment >= 18",
            name="ck_news2_adult_scope",
        ),

        CheckConstraint(
            "heart_rate_score BETWEEN 0 AND 3",
            name="ck_news2_heart_rate",
        ),

        CheckConstraint(
            "respiratory_rate_score BETWEEN 0 AND 3",
            name="ck_news2_respiratory_rate",
        ),

        CheckConstraint(
            "oxygen_saturation_score BETWEEN 0 AND 3",
            name="ck_news2_oxygen_saturation",
        ),

        CheckConstraint(
            "supplemental_oxygen_score IN (0, 2)",
            name="ck_news2_supplemental_oxygen",
        ),

        CheckConstraint(
            "systolic_bp_score BETWEEN 0 AND 3",
            name="ck_news2_systolic_bp",
        ),

        CheckConstraint(
            "temperature_score BETWEEN 0 AND 3",
            name="ck_news2_temperature",
        ),

        CheckConstraint(
            "consciousness_score IN (0, 3)",
            name="ck_news2_consciousness",
        ),

        CheckConstraint(
            "length(trim(scoring_version)) > 0",
            name="ck_news2_scoring_version",
        ),

        UniqueConstraint(
            "observation_id",
            "scoring_version",
            name="uq_news2_observation_version",
        ),

        Index(
            "ix_news2_created_at",
            "created_at",
        ),

        Index(
            "ix_news2_total_score",
            "total_score",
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

    scoring_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    oxygen_scale: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    scale2_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    age_at_assessment: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    heart_rate_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    respiratory_rate_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    oxygen_saturation_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    supplemental_oxygen_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    systolic_bp_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    temperature_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    consciousness_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    total_score: Mapped[int] = mapped_column(
        Integer,
        Computed(
            "heart_rate_score + "
            "respiratory_rate_score + "
            "oxygen_saturation_score + "
            "supplemental_oxygen_score + "
            "systolic_bp_score + "
            "temperature_score + "
            "consciousness_score",
            persisted=True,
        ),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @property
    def component_scores(self) -> dict:
        """Return individual score contributions."""

        return {
            "heart_rate": self.heart_rate_score,
            "respiratory_rate": self.respiratory_rate_score,
            "oxygen_saturation": self.oxygen_saturation_score,
            "supplemental_oxygen": (
                self.supplemental_oxygen_score
            ),
            "systolic_bp": self.systolic_bp_score,
            "temperature_c": self.temperature_score,
            "consciousness": self.consciousness_score,
        }

    @property
    def three_point_fields(self) -> list[str]:
        """Identify individual three-point components."""

        return [
            field
            for field, score in self.component_scores.items()
            if score == 3
        ]

    @property
    def has_three_point_component(self) -> bool:

        return bool(self.three_point_fields)

    def __repr__(self) -> str:

        return (
            f"<NEWS2Assessment "
            f"id={self.id} "
            f"score={self.total_score}>"
        )