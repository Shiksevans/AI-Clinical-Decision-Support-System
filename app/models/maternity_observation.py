"""Simulation-only maternal and fetal observations."""

from uuid import uuid4

import sqlalchemy as sa

from app.database import Base


def define_maternity_tables(metadata):

    panels = sa.Table(
        "maternity_panels",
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
            nullable=False,
        ),

        sa.Column(
            "pregnancy_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "fetus_id",
            sa.Uuid(),
            nullable=True,
        ),

        sa.Column(
            "subject_type",
            sa.String(12),
            nullable=False,
        ),

        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.Column(
            "recorded_by",
            sa.String(120),
            nullable=False,
        ),

        sa.Column(
            "setting",
            sa.String(100),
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
            default=True,
        ),

        sa.ForeignKeyConstraint(
            ["patient_id", "pregnancy_id"],
            [
                "pregnancy_episodes.patient_id",
                "pregnancy_episodes.id",
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            name="fk_maternity_pregnancy_owner",
        ),

        sa.ForeignKeyConstraint(
            ["pregnancy_id", "fetus_id"],
            [
                "pregnancy_fetuses.pregnancy_id",
                "pregnancy_fetuses.id",
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            name="fk_maternity_fetal_identity",
        ),

        sa.CheckConstraint(
            """
            (
                subject_type = 'maternal'
                AND fetus_id IS NULL
            )
            OR
            (
                subject_type = 'fetal'
                AND fetus_id IS NOT NULL
            )
            """,
            name="ck_maternity_subject_identity",
        ),

        sa.CheckConstraint(
            "simulation_only",
            name="ck_maternity_simulation",
        ),

        sa.CheckConstraint(
            "length(trim(recorded_by)) > 0",
            name="ck_maternity_recorder",
        ),

        sa.CheckConstraint(
            "length(trim(setting)) > 0",
            name="ck_maternity_setting",
        ),

        sa.Index(
            "ix_maternity_patient_time",
            "patient_id",
            "observed_at",
        ),

        sa.Index(
            "ix_maternity_episode_time",
            "pregnancy_id",
            "observed_at",
        ),

        sa.Index(
            "ix_maternity_fetus_time",
            "pregnancy_id",
            "fetus_id",
            "observed_at",
        ),
    )

    readings = sa.Table(
        "maternity_readings",
        metadata,

        sa.Column(
            "id",
            sa.Uuid(),
            primary_key=True,
            default=uuid4,
        ),

        sa.Column(
            "panel_id",
            sa.Uuid(),
            sa.ForeignKey(
                "maternity_panels.id",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
                name="fk_maternity_reading_panel",
            ),
            nullable=False,
        ),

        sa.Column("code", sa.String(80), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),

        sa.Column("number_value", sa.Numeric()),
        sa.Column("text_value", sa.Text()),
        sa.Column("missing_reason", sa.String(200)),
        sa.Column("method", sa.String(120)),
        sa.Column("body_site", sa.String(120)),
        sa.Column("device", sa.String(120)),
        sa.Column("notes", sa.Text()),

        sa.ForeignKeyConstraint(
            ["code", "revision", "kind", "unit"],
            [
                "ward_measurements.code",
                "ward_measurements.revision",
                "ward_measurements.kind",
                "ward_measurements.unit",
            ],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            name="fk_maternity_measurement_definition",
        ),

        sa.UniqueConstraint(
            "panel_id",
            "code",
            name="uq_maternity_panel_measurement",
        ),

        sa.CheckConstraint(
            "revision > 0",
            name="ck_maternity_revision",
        ),

        sa.CheckConstraint(
            """
            (
                missing_reason IS NOT NULL
                AND length(trim(missing_reason)) > 0
                AND number_value IS NULL
                AND text_value IS NULL
            )
            OR
            (
                missing_reason IS NULL
                AND
                (
                    (
                        kind = 'number'
                        AND number_value IS NOT NULL
                        AND text_value IS NULL
                        AND CAST(number_value AS TEXT)
                            NOT IN (
                                'NaN',
                                'Infinity',
                                '-Infinity',
                                'Inf',
                                '-Inf'
                            )
                    )
                    OR
                    (
                        kind = 'text'
                        AND text_value IS NOT NULL
                        AND length(trim(text_value)) > 0
                        AND number_value IS NULL
                    )
                )
            )
            """,
            name="ck_maternity_reading_value",
        ),

        sa.Index(
            "ix_maternity_measurement_history",
            "code",
            "revision",
            "panel_id",
        ),
    )

    return panels, readings


_panels, _readings = define_maternity_tables(Base.metadata)


class MaternityPanel(Base):
    __table__ = _panels


class MaternityReading(Base):
    __table__ = _readings
