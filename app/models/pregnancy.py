"""Synthetic pregnancy episode storage."""

from uuid import uuid4
import sqlalchemy as sa
from app.database import Base

metadata = Base.metadata


pregnancy_episodes = sa.Table(
    "pregnancy_episodes",
    metadata,

    sa.Column(
        "id",
        sa.Uuid(),
        primary_key=True,
        default=uuid4,
    ),

    sa.Column(
        "patient_id",
        sa.Uuid(),
        sa.ForeignKey(
            "patients.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    ),

    sa.Column(
        "status",
        sa.String(30),
        nullable=False,
    ),

    sa.Column(
        "last_menstrual_period",
        sa.Date(),
        nullable=True,
    ),

    sa.Column(
        "estimated_due_date",
        sa.Date(),
        nullable=True,
    ),

    sa.Column(
        "dating_method",
        sa.String(80),
        nullable=True,
    ),

    sa.Column(
        "dating_reference_date",
        sa.Date(),
        nullable=True,
    ),

    sa.Column(
        "gestational_age_days_at_reference",
        sa.Integer(),
        nullable=True,
    ),

    sa.Column(
        "pregnancy_end_date",
        sa.Date(),
        nullable=True,
    ),

    sa.Column(
        "gravidity",
        sa.Integer(),
        nullable=True,
    ),

    sa.Column(
        "parity",
        sa.Integer(),
        nullable=True,
    ),

    sa.Column(
        "fetal_count",
        sa.Integer(),
        nullable=True,
    ),

    sa.Column(
        "care_facility",
        sa.String(160),
        nullable=True,
    ),

    sa.Column(
        "recorded_by",
        sa.String(120),
        nullable=False,
    ),

    sa.Column(
        "notes",
        sa.Text(),
        nullable=True,
    ),

    sa.Column(
        "simulation_only",
        sa.Boolean(),
        nullable=False,
        server_default=sa.true(),
    ),

    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),

    sa.Column(
        "updated_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    ),

    sa.CheckConstraint(
        "status IN "
        "('active', 'completed', 'closed', 'entered_in_error')",
        name="ck_pregnancy_status",
    ),

    sa.CheckConstraint(
        "simulation_only",
        name="ck_pregnancy_simulation",
    ),

    sa.CheckConstraint(
        "length(trim(recorded_by)) > 0",
        name="ck_pregnancy_recorder",
    ),

    sa.CheckConstraint(
        "gravidity IS NULL OR gravidity >= 1",
        name="ck_pregnancy_gravidity",
    ),

    sa.CheckConstraint(
        "parity IS NULL OR parity >= 0",
        name="ck_pregnancy_parity",
    ),

    sa.CheckConstraint(
        "fetal_count IS NULL OR fetal_count >= 1",
        name="ck_pregnancy_fetal_count",
    ),

    sa.CheckConstraint(
        "gestational_age_days_at_reference IS NULL "
        "OR gestational_age_days_at_reference >= 0",
        name="ck_pregnancy_reference_age",
    ),

    sa.CheckConstraint(
        "(dating_reference_date IS NULL AND "
        "gestational_age_days_at_reference IS NULL) OR "
        "(dating_reference_date IS NOT NULL AND "
        "gestational_age_days_at_reference IS NOT NULL)",
        name="ck_pregnancy_reference_pair",
    ),

    sa.CheckConstraint(
        "status <> 'active' OR pregnancy_end_date IS NULL",
        name="ck_pregnancy_active_end",
    ),

    sa.CheckConstraint(
        "status <> 'completed' OR "
        "pregnancy_end_date IS NOT NULL",
        name="ck_pregnancy_completed_end",
    ),

    sa.CheckConstraint(
        "last_menstrual_period IS NULL OR "
        "pregnancy_end_date IS NULL OR "
        "pregnancy_end_date >= last_menstrual_period",
        name="ck_pregnancy_end_order",
    ),

    sa.CheckConstraint(
        "last_menstrual_period IS NULL OR "
        "estimated_due_date IS NULL OR "
        "estimated_due_date > last_menstrual_period",
        name="ck_pregnancy_due_order",
    ),

    sa.CheckConstraint(
        "dating_method IS NULL OR "
        "length(trim(dating_method)) > 0",
        name="ck_pregnancy_dating_method",
    ),

    sa.CheckConstraint(
        "care_facility IS NULL OR "
        "length(trim(care_facility)) > 0",
        name="ck_pregnancy_facility",
    ),
)

sa.Index(
    "ix_pregnancy_patient_created",
    pregnancy_episodes.c.patient_id,
    pregnancy_episodes.c.created_at,
)

sa.Index(
    "ix_pregnancy_patient_status",
    pregnancy_episodes.c.patient_id,
    pregnancy_episodes.c.status,
)

sa.Index(
    "uq_pregnancy_active_patient",
    pregnancy_episodes.c.patient_id,
    unique=True,
    postgresql_where=sa.text("status = 'active'"),
    sqlite_where=sa.text("status = 'active'"),
)



class PregnancyEpisode(Base):
    """A single documented pregnancy episode."""

    __table__ = pregnancy_episodes



# Composite ownership key for maternity observations.
from sqlalchemy import UniqueConstraint as _MaternityOwnerKey

PregnancyEpisode.__table__.append_constraint(
    _MaternityOwnerKey(
        "patient_id",
        "id",
        name="uq_pregnancy_owner_identity",
    )
)
