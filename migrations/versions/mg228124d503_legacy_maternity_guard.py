"""Protect legacy maternity codes from generic recording."""

import sqlalchemy as sa
from alembic import op

revision = "mg228124d503"
down_revision = "mc228124d502"
branch_labels = None
depends_on = None

LEGACY_CODES = ['cervical_dilation',
 'contraction_duration',
 'contraction_strength',
 'contractions_per_ten_minutes',
 'fetal_heart_rate',
 'fetal_movement',
 'fetal_presentation',
 'fundal_height',
 'gestational_age',
 'lochia',
 'maternal_pulse',
 'membrane_status',
 'uterine_tone',
 'vaginal_bleeding']


def upgrade():

    if len(LEGACY_CODES) != 14:
        raise RuntimeError("Expected 14 legacy maternity codes.")

    if len(set(LEGACY_CODES)) != 14:
        raise RuntimeError("Duplicate legacy maternity code.")

    if not all(
        code.replace("_", "").isalnum()
        and code.isascii()
        for code in LEGACY_CODES
    ):
        raise RuntimeError("Invalid legacy maternity code.")

    connection = op.get_bind()

    catalogue = sa.table(
        "ward_measurements",
        sa.column("code", sa.String(80)),
    )

    available = set(
        connection.execute(
            sa.select(catalogue.c.code)
            .where(catalogue.c.code.in_(LEGACY_CODES))
        ).scalars()
    )

    if available != set(LEGACY_CODES):
        raise RuntimeError(
            "Missing legacy maternity definitions."
        )

    literals = ", ".join(
        "'" + code + "'" for code in LEGACY_CODES
    )

    op.execute(
        """
        CREATE FUNCTION wardlight_legacy_maternity_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $guard$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                IF OLD.code IN ("""
        + literals
        + """) THEN
                    RAISE EXCEPTION
                        'Historical maternity readings cannot be modified through ward recording'
                        USING ERRCODE = '23514',
                        CONSTRAINT = 'ck_ward_legacy_maternity';
                END IF;
            END IF;

            IF NEW.code IN ("""
        + literals
        + """) THEN
                RAISE EXCEPTION
                    'Maternity measurement requires dedicated recording'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_ward_legacy_maternity';
            END IF;

            RETURN NEW;
        END;
        $guard$;
        """
    )

    op.execute("""
        CREATE TRIGGER trg_ward_legacy_maternity
        BEFORE INSERT OR UPDATE ON ward_readings
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_legacy_maternity_guard()
    """)


def downgrade():

    op.execute("""
        DROP TRIGGER trg_ward_legacy_maternity
        ON ward_readings
    """)

    op.execute("""
        DROP FUNCTION wardlight_legacy_maternity_guard()
    """)
