"""Protect postpartum observation relationships and timestamps.

Revision ID: pp228124d802
Revises: pp228124d801

Simulation-only documentation safeguards.
No diagnostic or treatment rules.
"""

from alembic import op


revision = "pp228124d802"
down_revision = "pp228124d801"
branch_labels = None
depends_on = None


LINK_FUNCTION = """
CREATE FUNCTION wardlight_validate_postpartum_link()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    delivery_status text;
    delivery_completed timestamptz;
    delivery_simulation boolean;
    panel_observed timestamptz;
    panel_subject text;
    panel_fetus uuid;
    panel_simulation boolean;
BEGIN

    IF TG_OP = 'UPDATE' THEN
        IF NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION
                'Postpartum linkage is immutable'
                USING ERRCODE = '23514';
        END IF;

        RETURN NEW;
    END IF;

    SELECT
        status,
        completed_at,
        simulation_only
    INTO
        delivery_status,
        delivery_completed,
        delivery_simulation
    FROM delivery_episodes
    WHERE id = NEW.delivery_id
      AND patient_id = NEW.patient_id
      AND pregnancy_id = NEW.pregnancy_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Postpartum delivery ownership mismatch'
            USING ERRCODE = '23503';
    END IF;

    IF delivery_status IS DISTINCT FROM 'completed'
       OR delivery_completed IS NULL
       OR delivery_simulation IS DISTINCT FROM TRUE
    THEN
        RAISE EXCEPTION
            'Postpartum requires a completed simulation delivery'
            USING ERRCODE = '23514';
    END IF;

    SELECT
        observed_at,
        subject_type,
        fetus_id,
        simulation_only
    INTO
        panel_observed,
        panel_subject,
        panel_fetus,
        panel_simulation
    FROM maternity_panels
    WHERE id = NEW.panel_id
      AND patient_id = NEW.patient_id
      AND pregnancy_id = NEW.pregnancy_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Postpartum panel ownership mismatch'
            USING ERRCODE = '23503';
    END IF;

    IF panel_subject IS DISTINCT FROM 'maternal'
       OR panel_fetus IS NOT NULL
       OR panel_simulation IS DISTINCT FROM TRUE
    THEN
        RAISE EXCEPTION
            'Postpartum requires a maternal simulation panel'
            USING ERRCODE = '23514';
    END IF;

    IF panel_observed IS NULL
       OR panel_observed < delivery_completed
    THEN
        RAISE EXCEPTION
            'Postpartum observation precedes delivery completion'
            USING ERRCODE = '23514';
    END IF;

    IF panel_observed > clock_timestamp() THEN
        RAISE EXCEPTION
            'Postpartum observation cannot be in the future'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.simulation_only IS DISTINCT FROM TRUE
       OR NEW.subject_type IS DISTINCT FROM 'maternal'
    THEN
        RAISE EXCEPTION
            'Invalid postpartum linkage context'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;
"""


PANEL_FUNCTION = """
CREATE FUNCTION wardlight_protect_postpartum_panel()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN

    IF NEW.observed_at IS DISTINCT FROM OLD.observed_at
       OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
       OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
       OR NEW.subject_type IS DISTINCT FROM OLD.subject_type
       OR NEW.fetus_id IS DISTINCT FROM OLD.fetus_id
       OR NEW.simulation_only IS DISTINCT FROM OLD.simulation_only
    THEN

        IF EXISTS (
            SELECT 1
            FROM postpartum_links
            WHERE panel_id = OLD.id
        ) THEN
            RAISE EXCEPTION
                'Linked postpartum panel context is immutable'
                USING ERRCODE = '23514';
        END IF;

    END IF;

    RETURN NEW;
END;
$$;
"""


DELIVERY_FUNCTION = """
CREATE FUNCTION wardlight_protect_postpartum_delivery()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN

    IF EXISTS (
        SELECT 1
        FROM postpartum_links
        WHERE delivery_id = OLD.id
    ) THEN

        IF NEW.completed_at IS DISTINCT FROM OLD.completed_at
           OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
           OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
           OR NEW.simulation_only IS DISTINCT FROM OLD.simulation_only
        THEN
            RAISE EXCEPTION
                'Linked postpartum delivery context is immutable'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.status IS DISTINCT FROM OLD.status
           AND NOT (
               OLD.status = 'completed'
               AND NEW.status = 'entered_in_error'
           )
        THEN
            RAISE EXCEPTION
                'Invalid linked postpartum delivery transition'
                USING ERRCODE = '23514';
        END IF;

    END IF;

    RETURN NEW;
END;
$$;
"""


DELETE_FUNCTION = """
CREATE FUNCTION wardlight_protect_postpartum_link_delete()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN

    RAISE EXCEPTION
        'Permanent postpartum linkage cannot be deleted'
        USING ERRCODE = '23514';

    RETURN OLD;
END;
$$;
"""


def upgrade():

    op.execute(LINK_FUNCTION)
    op.execute(PANEL_FUNCTION)
    op.execute(DELIVERY_FUNCTION)
    op.execute(DELETE_FUNCTION)

    op.execute("""
        CREATE TRIGGER trg_postpartum_link_validation
        BEFORE INSERT OR UPDATE
        ON postpartum_links
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_validate_postpartum_link()
    """)

    op.execute("""
        CREATE TRIGGER trg_postpartum_panel_protection
        BEFORE UPDATE
        ON maternity_panels
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_protect_postpartum_panel()
    """)

    op.execute("""
        CREATE TRIGGER trg_postpartum_delivery_protection
        BEFORE UPDATE
        ON delivery_episodes
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_protect_postpartum_delivery()
    """)

    op.execute("""
        CREATE TRIGGER trg_postpartum_link_delete_protection
        BEFORE DELETE
        ON postpartum_links
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_protect_postpartum_link_delete()
    """)


def downgrade():

    op.execute("""
        DROP TRIGGER trg_postpartum_link_delete_protection
        ON postpartum_links
    """)

    op.execute("""
        DROP TRIGGER trg_postpartum_delivery_protection
        ON delivery_episodes
    """)

    op.execute("""
        DROP TRIGGER trg_postpartum_panel_protection
        ON maternity_panels
    """)

    op.execute("""
        DROP TRIGGER trg_postpartum_link_validation
        ON postpartum_links
    """)

    op.execute("""
        DROP FUNCTION wardlight_protect_postpartum_link_delete()
    """)

    op.execute("""
        DROP FUNCTION wardlight_protect_postpartum_delivery()
    """)

    op.execute("""
        DROP FUNCTION wardlight_protect_postpartum_panel()
    """)

    op.execute("""
        DROP FUNCTION wardlight_validate_postpartum_link()
    """)