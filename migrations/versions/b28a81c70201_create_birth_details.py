"""Create optional patient birth details."""

from alembic import op
import sqlalchemy as sa


revision = "b28a81c70201"
down_revision = "a8249dc05101"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "birth_details",
        sa.Column(
            "patient_id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "local_birth_time",
            sa.Time(),
            nullable=True,
        ),
        sa.Column(
            "utc_offset_minutes",
            sa.SmallInteger(),
            nullable=True,
        ),
        sa.Column(
            "gestational_age_days",
            sa.Integer(),
            nullable=True,
        ),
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
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("patient_id"),
    )


def downgrade():
    op.drop_table("birth_details")
