"""Protect postpartum measurement content.

Revision ID: pp228124d803
Revises: pp228124d802

Simulation-only documentation.
No clinical thresholds or treatment recommendations.
"""

from alembic import op


revision = "pp228124d803"
down_revision = "pp228124d802"
branch_labels = None
depends_on = None


VALIDATE_FUNCTION = """
CREATE FUNCTION wardlight_validate_postpartum_readings()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN

    -- Serialize linkage creation with reading modifications.

    PERFORM 1
    FROM maternity_panels
    WHERE id = NEW.panel_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Postpartum observation panel not found'
            USING ERRCODE = '23503';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM maternity_readings
        WHERE panel_id = NEW.panel_id
    ) THEN
        RAISE EXCEPTION
            'Postpartum panel requires at least one reading'
            USING ERRCODE = '23514';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM maternity_readings
        WHERE panel_id = NEW.panel_id
          AND code NOT IN (
              'maternal_pulse',
              'vaginal_bleeding',
              'lochia',
              'uterine_tone'
          )
    ) THEN
        RAISE EXCEPTION
            'Unsupported postpartum measurement'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;

END;
$$;
"""


PROTECT_FUNCTION = """
CREATE FUNCTION wardlight_protect_postpartum_readings()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    old_panel uuid;
    new_panel uuid;
    target_panel uuid;
BEGIN

    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        old_panel := OLD.panel_id;
    END IF;

    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        new_panel := NEW.panel_id;
    END IF;

    -- Acquire panel locks in a deterministic order.

    FOR target_panel IN
        SELECT id
        FROM maternity_panels
        WHERE id = old_panel
           OR id = new_panel
        ORDER BY id
        FOR UPDATE
    LOOP

        IF EXISTS (
            SELECT 1
            FROM postpartum_links
            WHERE panel_id = target_panel
        ) THEN
            RAISE EXCEPTION
                'Linked postpartum readings are immutable'
                USING ERRCODE = '23514';
        END IF;

    END LOOP;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;

END;
$$;
"""


def upgrade():

    # Refuse installation over inconsistent existing records.

    op.execute("""
        DO $$
        BEGIN

            IF EXISTS (
                SELECT 1
                FROM postpartum_links AS link
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM maternity_readings AS reading
                    WHERE reading.panel_id = link.panel_id
                )
            ) THEN
                RAISE EXCEPTION
                    'Existing postpartum panel has no readings';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM postpartum_links AS link
                JOIN maternity_readings AS reading
                  ON reading.panel_id = link.panel_id
                WHERE reading.code NOT IN (
                    'maternal_pulse',
                    'vaginal_bleeding',
                    'lochia',
                    'uterine_tone'
                )
            ) THEN
                RAISE EXCEPTION
                    'Existing postpartum panel has invalid readings';
            END IF;

        END;
        $$;
    """)

    op.execute(VALIDATE_FUNCTION)
    op.execute(PROTECT_FUNCTION)

    op.execute("""
        CREATE TRIGGER trg_postpartum_reading_validation
        BEFORE INSERT
        ON postpartum_links
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_validate_postpartum_readings()
    """)

    op.execute("""
        CREATE TRIGGER trg_postpartum_reading_protection
        BEFORE INSERT OR UPDATE OR DELETE
        ON maternity_readings
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_protect_postpartum_readings()
    """)


def downgrade():

    op.execute("""
        DROP TRIGGER trg_postpartum_reading_protection
        ON maternity_readings
    """)

    op.execute("""
        DROP TRIGGER trg_postpartum_reading_validation
        ON postpartum_links
    """)

    op.execute("""
        DROP FUNCTION wardlight_protect_postpartum_readings()
    """)

    op.execute("""
        DROP FUNCTION wardlight_validate_postpartum_readings()
    """)