"""PostgreSQL lifecycle integrity across delivery relationships."""


TABLES = (
    "delivery_episodes",
    "birth_outcomes",
    "newborn_links",
)


def relationship_guard_statements(
    table: str,
    schema: str = "public",
):
    """Build cross-table PostgreSQL guard definitions."""

    if table not in TABLES:
        raise ValueError("Unsupported delivery table.")

    if schema not in {"public", "pg_temp"}:
        raise ValueError("Unsupported database schema.")

    function = f"wardlight_{table}_relationship_guard"
    trigger = f"trg_{table}_relationship_guard"

    if table == "delivery_episodes":

        body = f"""
            IF TG_OP = 'INSERT' THEN
                IF NEW.status = 'entered_in_error' THEN
                    RAISE EXCEPTION
                        'New delivery cannot start as invalidated'
                        USING ERRCODE = '23514';
                END IF;

                RETURN NEW;
            END IF;

            IF OLD.status <> 'entered_in_error'
               AND NEW.status = 'entered_in_error'
            THEN
                IF EXISTS (
                    SELECT 1
                    FROM {schema}.birth_outcomes AS outcome
                    WHERE outcome.delivery_id = OLD.id
                      AND outcome.record_status = 'current'
                ) THEN
                    RAISE EXCEPTION
                        'Delivery has current birth outcomes'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
        """

    elif table == "birth_outcomes":

        body = f"""
            IF TG_OP = 'INSERT' THEN

                IF NEW.record_status <> 'current' THEN
                    RAISE EXCEPTION
                        'New outcome must be current'
                        USING ERRCODE = '23514';
                END IF;

                PERFORM 1
                FROM {schema}.delivery_episodes AS delivery
                WHERE delivery.id = NEW.delivery_id
                  AND delivery.patient_id = NEW.patient_id
                  AND delivery.pregnancy_id = NEW.pregnancy_id
                  AND delivery.status <> 'entered_in_error'
                  AND delivery.simulation_only IS TRUE
                FOR UPDATE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION
                        'Outcome requires a matching current delivery'
                        USING ERRCODE = '23514';
                END IF;

                RETURN NEW;
            END IF;

            IF OLD.record_status = 'current'
               AND NEW.record_status = 'entered_in_error'
            THEN
                IF EXISTS (
                    SELECT 1
                    FROM {schema}.newborn_links AS link
                    WHERE link.birth_outcome_id = OLD.id
                      AND link.record_status = 'current'
                ) THEN
                    RAISE EXCEPTION
                        'Birth outcome has current newborn links'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
        """

    else:

        body = f"""
            IF TG_OP = 'INSERT' THEN

                IF NEW.record_status <> 'current' THEN
                    RAISE EXCEPTION
                        'New newborn link must be current'
                        USING ERRCODE = '23514';
                END IF;

                PERFORM 1
                FROM {schema}.birth_outcomes AS outcome
                WHERE outcome.id = NEW.birth_outcome_id
                  AND outcome.patient_id =
                      NEW.maternal_patient_id
                  AND outcome.record_status = 'current'
                  AND outcome.simulation_only IS TRUE
                FOR UPDATE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION
                        'Newborn link requires a matching current outcome'
                        USING ERRCODE = '23514';
                END IF;

                RETURN NEW;
            END IF;
        """

    function_sql = f"""
        CREATE FUNCTION {schema}.{function}()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN

            {body}

            RETURN NEW;

        END;
        $wardlight$
    """

    trigger_sql = f"""
        CREATE TRIGGER {trigger}
        BEFORE INSERT OR UPDATE
        ON {schema}.{table}
        FOR EACH ROW
        EXECUTE FUNCTION {schema}.{function}()
    """

    return function_sql, trigger_sql


def relationship_guard_removal_statements(
    table: str,
    schema: str = "public",
):
    """Build reversible relationship guard removal statements."""

    if table not in TABLES:
        raise ValueError("Unsupported delivery table.")

    if schema not in {"public", "pg_temp"}:
        raise ValueError("Unsupported database schema.")

    return (
        f"DROP TRIGGER IF EXISTS "
        f"trg_{table}_relationship_guard "
        f"ON {schema}.{table}",

        f"DROP FUNCTION IF EXISTS "
        f"{schema}.wardlight_{table}_relationship_guard()",
    )