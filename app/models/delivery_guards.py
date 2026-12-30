"""PostgreSQL identity and lifecycle guards for delivery records."""

GUARDED_TABLES = {
    "delivery_episodes": {
        "status": "status",
        "identity": (
            "id",
            "patient_id",
            "pregnancy_id",
            "idempotency_key",
            "recorded_by",
            "created_at",
            "simulation_only",
        ),
    },
    "birth_outcomes": {
        "status": "record_status",
        "identity": (
            "id",
            "patient_id",
            "pregnancy_id",
            "delivery_id",
            "fetus_id",
            "birth_order",
            "idempotency_key",
            "recorded_by",
            "created_at",
            "simulation_only",
        ),
    },
    "newborn_links": {
        "status": "record_status",
        "identity": (
            "id",
            "maternal_patient_id",
            "birth_outcome_id",
            "newborn_patient_id",
            "idempotency_key",
            "linked_by",
            "linked_at",
            "simulation_only",
        ),
    },
}


def guard_statements(table: str, schema: str = "public"):
    """Return PostgreSQL statements without executing them."""

    if table not in GUARDED_TABLES:
        raise ValueError("Unsupported delivery table.")

    if schema not in {"public", "pg_temp"}:
        raise ValueError("Unsupported database schema.")

    config = GUARDED_TABLES[table]

    status = config["status"]

    identity = "\n OR ".join(
        f"NEW.{column} IS DISTINCT FROM OLD.{column}"
        for column in config["identity"]
    )

    function = f"wardlight_{table}_guard"

    trigger = f"trg_{table}_guard"

    lifecycle = ""

    if table == "delivery_episodes":
        lifecycle = """
            IF OLD.status IS DISTINCT FROM NEW.status THEN

                IF NOT (
                    (
                        OLD.status = 'draft'
                        AND NEW.status IN (
                            'in_progress',
                            'entered_in_error'
                        )
                    )
                    OR
                    (
                        OLD.status = 'in_progress'
                        AND NEW.status IN (
                            'completed',
                            'entered_in_error'
                        )
                    )
                    OR
                    (
                        OLD.status = 'completed'
                        AND NEW.status = 'entered_in_error'
                    )
                ) THEN
                    RAISE EXCEPTION
                        'Invalid delivery status transition'
                        USING ERRCODE = '23514';
                END IF;

            END IF;

            IF OLD.status = 'completed'
               AND NEW.status <> 'entered_in_error'
               AND NEW IS DISTINCT FROM OLD
            THEN
                RAISE EXCEPTION
                    'Completed delivery documentation is locked'
                    USING ERRCODE = '23514';
            END IF;
        """

    else:
        lifecycle = f"""
            IF OLD.{status} IS DISTINCT FROM NEW.{status}
               AND NOT (
                   OLD.{status} = 'current'
                   AND NEW.{status} = 'entered_in_error'
               )
            THEN
                RAISE EXCEPTION
                    'Invalid historical record transition'
                    USING ERRCODE = '23514';
            END IF;
        """

    update_timestamp = ""

    if table in {"delivery_episodes", "birth_outcomes"}:
        update_timestamp = """
            NEW.updated_at = CURRENT_TIMESTAMP;
        """

    function_sql = f"""
        CREATE FUNCTION {schema}.{function}()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Permanent delivery record deletion is prohibited'
                    USING ERRCODE = '23514';
            END IF;

            IF OLD.{status} = 'entered_in_error' THEN
                RAISE EXCEPTION
                    'Historical delivery records are immutable'
                    USING ERRCODE = '23514';
            END IF;

            IF {identity} THEN
                RAISE EXCEPTION
                    'Delivery record identity cannot be reassigned'
                    USING ERRCODE = '23514';
            END IF;

            {lifecycle}

            IF NEW.{status} = 'entered_in_error' THEN

                IF NEW.entered_in_error_by IS NULL
                   OR btrim(NEW.entered_in_error_by) = ''
                   OR NEW.entered_in_error_reason IS NULL
                   OR btrim(NEW.entered_in_error_reason) = ''
                   OR NEW.entered_in_error_at IS NULL
                THEN
                    RAISE EXCEPTION
                        'Complete correction metadata is required'
                        USING ERRCODE = '23514';
                END IF;

                IF (
                    to_jsonb(NEW)
                    - ARRAY[
                        '{status}',
                        'entered_in_error_at',
                        'entered_in_error_by',
                        'entered_in_error_reason',
                        'updated_at'
                    ]::text[]
                ) IS DISTINCT FROM (
                    to_jsonb(OLD)
                    - ARRAY[
                        '{status}',
                        'entered_in_error_at',
                        'entered_in_error_by',
                        'entered_in_error_reason',
                        'updated_at'
                    ]::text[]
                ) THEN
                    RAISE EXCEPTION
                        'Original information cannot change during correction'
                        USING ERRCODE = '23514';
                END IF;

            END IF;

            {update_timestamp}

            RETURN NEW;

        END;
        $wardlight$
    """

    trigger_sql = f"""
        CREATE TRIGGER {trigger}
        BEFORE UPDATE OR DELETE
        ON {schema}.{table}
        FOR EACH ROW
        EXECUTE FUNCTION {schema}.{function}()
    """

    return function_sql, trigger_sql


def guard_removal_statements(table: str, schema: str = "public"):
    """Return statements for controlled migration rollback."""

    if table not in GUARDED_TABLES:
        raise ValueError("Unsupported delivery table.")

    if schema not in {"public", "pg_temp"}:
        raise ValueError("Unsupported database schema.")

    return (
        f"DROP TRIGGER IF EXISTS trg_{table}_guard "
        f"ON {schema}.{table}",
        f"DROP FUNCTION IF EXISTS "
        f"{schema}.wardlight_{table}_guard()",
    )