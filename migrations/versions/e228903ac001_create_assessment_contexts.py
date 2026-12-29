"""Create assessment context storage."""

from alembic import op
import sqlalchemy as sa


revision = "e228903ac001"
down_revision = "b28a81c70201"
branch_labels = None
depends_on = None


def upgrade() -> None:

    op.create_table(
        "assessment_contexts",

        sa.Column(
            "id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "observation_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "date_of_birth",
            sa.Date(),
            nullable=True,
        ),

        sa.Column(
            "observation_date",
            sa.Date(),
            nullable=False,
        ),

        sa.Column(
            "age_years",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "calendar_days",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "population",
            sa.String(50),
            nullable=False,
        ),

        sa.Column(
            "setting",
            sa.String(100),
            nullable=True,
        ),

        sa.Column(
            "supported_setting",
            sa.Boolean(),
            nullable=True,
        ),

        sa.Column(
            "eligible_adult_demo",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "pregnant",
            sa.Boolean(),
            nullable=True,
        ),

        sa.Column(
            "postpartum",
            sa.Boolean(),
            nullable=True,
        ),

        sa.Column(
            "patient_active",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "ai_model_population_confirmed",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "documentation_eligible",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "adult_alerts_eligible",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "news2_eligible",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "ai_eligible",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "exclusion_reasons",
            sa.JSON(none_as_null=True),
            nullable=False,
        ),

        sa.Column(
            "policy_version",
            sa.String(100),
            nullable=False,
        ),

        sa.Column(
            "simulation_only",
            sa.Boolean(),
            nullable=False,
        ),

        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["clinical_observations.id"],
            ondelete="RESTRICT",
        ),

        sa.UniqueConstraint(
            "observation_id",
            name="uq_assessment_context_observation",
        ),

        sa.CheckConstraint(
            "simulation_only = true",
            name="ck_context_simulation_only",
        ),

        sa.CheckConstraint(
            "age_years IS NULL OR age_years >= 0",
            name="ck_context_age_years",
        ),

        sa.CheckConstraint(
            "calendar_days IS NULL OR calendar_days >= 0",
            name="ck_context_calendar_days",
        ),

        sa.CheckConstraint(
            "length(trim(policy_version)) > 0",
            name="ck_context_policy_version",
        ),

        sa.CheckConstraint(
            "length(trim(population)) > 0",
            name="ck_context_population",
        ),

        sa.CheckConstraint(
            "setting IS NULL OR length(trim(setting)) > 0",
            name="ck_context_setting",
        ),

        sa.CheckConstraint(
            "NOT (adult_alerts_eligible OR news2_eligible "
            "OR ai_eligible) OR "
            "(age_years IS NOT NULL AND age_years >= 18 "
            "AND date_of_birth IS NOT NULL "
            "AND observation_date >= date_of_birth "
            "AND calendar_days IS NOT NULL "
            "AND eligible_adult_demo IS TRUE "
            "AND pregnant IS FALSE "
            "AND postpartum IS FALSE "
            "AND supported_setting IS TRUE "
            "AND setting IS NOT NULL "
            "AND patient_active IS TRUE "
            "AND documentation_eligible IS TRUE)",
            name="ck_context_adult_eligibility",
        ),

        sa.CheckConstraint(
            "NOT ai_eligible OR "
            "ai_model_population_confirmed IS TRUE",
            name="ck_context_ai_population",
        ),
    )

    op.create_index(
        "ix_assessment_context_evaluated_at",
        "assessment_contexts",
        ["evaluated_at"],
        unique=False,
    )

    op.create_index(
        "ix_assessment_context_population",
        "assessment_contexts",
        ["population"],
        unique=False,
    )


def downgrade() -> None:

    op.drop_index(
        "ix_assessment_context_population",
        table_name="assessment_contexts",
    )

    op.drop_index(
        "ix_assessment_context_evaluated_at",
        table_name="assessment_contexts",
    )

    op.drop_table("assessment_contexts")
