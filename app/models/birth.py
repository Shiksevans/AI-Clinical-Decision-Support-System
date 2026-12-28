import sqlalchemy as sa

from app.database import Base


class BirthDetails(Base):
    __tablename__ = "birth_details"

    patient_id = sa.Column(
        sa.Uuid,
        sa.ForeignKey(
            "patients.id",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )

    local_birth_time = sa.Column(
        sa.Time,
        nullable=True,
    )

    utc_offset_minutes = sa.Column(
        sa.SmallInteger,
        nullable=True,
    )

    gestational_age_days = sa.Column(
        sa.Integer,
        nullable=True,
    )

    __table_args__ = (
        sa.CheckConstraint(
            "local_birth_time IS NOT NULL "
            "OR gestational_age_days IS NOT NULL",
            name="ck_birth_known",
        ),
        sa.CheckConstraint(
            "utc_offset_minutes IS NULL OR "
            "(local_birth_time IS NOT NULL AND "
            "utc_offset_minutes BETWEEN -840 AND 840)",
            name="ck_birth_offset",
        ),
        sa.CheckConstraint(
            "gestational_age_days IS NULL "
            "OR gestational_age_days > 0",
            name="ck_birth_days",
        ),
    )
