"""Create maternal and fetal observation storage."""

from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "mf228124d501"
down_revision = "pd228124d003"
branch_labels = None
depends_on = None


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


def upgrade():

    op.create_unique_constraint(
        "uq_pregnancy_owner_identity",
        "pregnancy_episodes",
        ["patient_id", "id"],
    )

    metadata = sa.MetaData()

    sa.Table(
        "pregnancy_episodes",
        metadata,
        sa.Column("patient_id", sa.Uuid()),
        sa.Column("id", sa.Uuid(), primary_key=True),
    )

    sa.Table(
        "pregnancy_fetuses",
        metadata,
        sa.Column("pregnancy_id", sa.Uuid()),
        sa.Column("id", sa.Uuid(), primary_key=True),
    )

    sa.Table(
        "ward_measurements",
        metadata,
        sa.Column("code", sa.String(80)),
        sa.Column("revision", sa.Integer()),
        sa.Column("kind", sa.String(12)),
        sa.Column("unit", sa.String(30)),
    )

    panels, readings = define_maternity_tables(metadata)

    panels.create(op.get_bind())
    readings.create(op.get_bind())

    op.execute("""
        CREATE FUNCTION wardlight_maternity_identity_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $guard$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
               OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
               OR NEW.fetus_id IS DISTINCT FROM OLD.fetus_id
               OR NEW.subject_type IS DISTINCT FROM OLD.subject_type
            THEN
                RAISE EXCEPTION
                    'Maternity panel identity cannot be changed'
                    USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $guard$;
    """)

    op.execute("""
        CREATE TRIGGER trg_maternity_identity_guard
        BEFORE UPDATE ON maternity_panels
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_maternity_identity_guard()
    """)

    op.execute("""
        CREATE FUNCTION wardlight_maternity_reading_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $guard$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.panel_id IS DISTINCT FROM OLD.panel_id
               OR NEW.code IS DISTINCT FROM OLD.code
               OR NEW.revision IS DISTINCT FROM OLD.revision
            THEN
                RAISE EXCEPTION
                    'Maternity reading identity cannot be changed'
                    USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $guard$;
    """)

    op.execute("""
        CREATE TRIGGER trg_maternity_reading_guard
        BEFORE UPDATE ON maternity_readings
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_maternity_reading_guard()
    """)


def downgrade():

    connection = op.get_bind()

    connection.execute(sa.text(
        "LOCK TABLE maternity_panels, maternity_readings "
        "IN ACCESS EXCLUSIVE MODE"
    ))

    for table in ["maternity_panels", "maternity_readings"]:

        count = connection.execute(
            sa.text(f"SELECT count(*) FROM {table}")
        ).scalar_one()

        if count:
            raise RuntimeError(
                "Downgrade refused because maternity "
                "observation records exist."
            )

    op.drop_table("maternity_readings")
    op.drop_table("maternity_panels")

    op.execute(
        "DROP FUNCTION wardlight_maternity_reading_guard()"
    )

    op.execute(
        "DROP FUNCTION wardlight_maternity_identity_guard()"
    )

    op.drop_constraint(
        "uq_pregnancy_owner_identity",
        "pregnancy_episodes",
        type_="unique",
    )
