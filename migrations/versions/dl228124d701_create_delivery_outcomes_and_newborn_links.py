"""Create delivery episodes, birth outcomes and newborn links.

Revision ID: dl228124d701
Revises: mg228124d503

Simulation-only delivery recording infrastructure.

The PostgreSQL definitions are frozen at migration creation.
Application model changes do not modify this historical revision.

Downgrade requires empty delivery tables to prevent data loss.
"""

from alembic import op
import sqlalchemy as sa
import re


revision = "dl228124d701"
down_revision = "mg228124d503"
branch_labels = None
depends_on = None


TABLE_SQL = (
    r"""
CREATE TABLE public.delivery_episodes (
	id UUID NOT NULL,
	patient_id UUID NOT NULL,
	pregnancy_id UUID NOT NULL,
	status VARCHAR(30) DEFAULT 'draft' NOT NULL,
	facility VARCHAR(160),
	started_at TIMESTAMP WITH TIME ZONE,
	completed_at TIMESTAMP WITH TIME ZONE,
	recorded_by VARCHAR(120) NOT NULL,
	notes TEXT,
	idempotency_key UUID NOT NULL,
	simulation_only BOOLEAN DEFAULT true NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	entered_in_error_at TIMESTAMP WITH TIME ZONE,
	entered_in_error_by VARCHAR(120),
	entered_in_error_reason TEXT,
	PRIMARY KEY (id),
	CONSTRAINT ck_delivery_correction_metadata CHECK ((status = 'entered_in_error' AND entered_in_error_at IS NOT NULL AND entered_in_error_by IS NOT NULL AND length(trim(entered_in_error_by)) > 0 AND entered_in_error_reason IS NOT NULL AND length(trim(entered_in_error_reason)) > 0) OR (status <> 'entered_in_error' AND entered_in_error_at IS NULL AND entered_in_error_by IS NULL AND entered_in_error_reason IS NULL)),
	CONSTRAINT fk_delivery_pregnancy_owner FOREIGN KEY(patient_id, pregnancy_id) REFERENCES public.pregnancy_episodes (patient_id, id) ON DELETE RESTRICT ON UPDATE RESTRICT,
	CONSTRAINT uq_delivery_owner_identity UNIQUE (patient_id, pregnancy_id, id),
	CONSTRAINT uq_delivery_request UNIQUE (patient_id, idempotency_key),
	CONSTRAINT ck_delivery_status CHECK (status IN ('draft', 'in_progress', 'completed', 'entered_in_error')),
	CONSTRAINT ck_delivery_simulation CHECK (simulation_only),
	CONSTRAINT ck_delivery_recorder CHECK (length(trim(recorded_by)) > 0),
	CONSTRAINT ck_delivery_facility CHECK (facility IS NULL OR length(trim(facility)) > 0),
	CONSTRAINT ck_delivery_time_order CHECK (completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)),
	CONSTRAINT ck_delivery_completion_time CHECK (status <> 'completed' OR completed_at IS NOT NULL),
	CONSTRAINT ck_delivery_start_time CHECK (status <> 'in_progress' OR started_at IS NOT NULL),
	CONSTRAINT ck_delivery_open_completion CHECK (status NOT IN ('draft', 'in_progress') OR completed_at IS NULL)
)
""",
    r"""
CREATE TABLE public.birth_outcomes (
	id UUID NOT NULL,
	patient_id UUID NOT NULL,
	pregnancy_id UUID NOT NULL,
	delivery_id UUID NOT NULL,
	fetus_id UUID NOT NULL,
	birth_order INTEGER NOT NULL,
	birth_at TIMESTAMP WITH TIME ZONE,
	outcome_code VARCHAR(60),
	delivery_method_code VARCHAR(60),
	birth_weight_g NUMERIC(10, 2),
	recorded_by VARCHAR(120) NOT NULL,
	notes TEXT,
	idempotency_key UUID NOT NULL,
	simulation_only BOOLEAN DEFAULT true NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	record_status VARCHAR(30) DEFAULT 'current' NOT NULL,
	entered_in_error_at TIMESTAMP WITH TIME ZONE,
	entered_in_error_by VARCHAR(120),
	entered_in_error_reason TEXT,
	PRIMARY KEY (id),
	CONSTRAINT ck_outcome_record_status CHECK (record_status IN ('current', 'entered_in_error')),
	CONSTRAINT ck_outcome_correction_metadata CHECK ((record_status = 'entered_in_error' AND entered_in_error_at IS NOT NULL AND entered_in_error_by IS NOT NULL AND length(trim(entered_in_error_by)) > 0 AND entered_in_error_reason IS NOT NULL AND length(trim(entered_in_error_reason)) > 0) OR (record_status <> 'entered_in_error' AND entered_in_error_at IS NULL AND entered_in_error_by IS NULL AND entered_in_error_reason IS NULL)),
	CONSTRAINT fk_outcome_delivery_owner FOREIGN KEY(patient_id, pregnancy_id, delivery_id) REFERENCES public.delivery_episodes (patient_id, pregnancy_id, id) ON DELETE RESTRICT ON UPDATE RESTRICT,
	CONSTRAINT fk_outcome_fetus_owner FOREIGN KEY(pregnancy_id, fetus_id) REFERENCES public.pregnancy_fetuses (pregnancy_id, id) ON DELETE RESTRICT ON UPDATE RESTRICT,
	CONSTRAINT uq_outcome_maternal_identity UNIQUE (patient_id, id),
	CONSTRAINT uq_outcome_request UNIQUE (delivery_id, idempotency_key),
	CONSTRAINT ck_outcome_positive_order CHECK (birth_order >= 1),
	CONSTRAINT ck_outcome_simulation CHECK (simulation_only),
	CONSTRAINT ck_outcome_recorder CHECK (length(trim(recorded_by)) > 0),
	CONSTRAINT ck_outcome_code CHECK (outcome_code IS NULL OR length(trim(outcome_code)) > 0),
	CONSTRAINT ck_outcome_method CHECK (delivery_method_code IS NULL OR length(trim(delivery_method_code)) > 0),
	CONSTRAINT ck_outcome_positive_weight CHECK (birth_weight_g IS NULL OR birth_weight_g > 0)
)
""",
    r"""
CREATE TABLE public.newborn_links (
	id UUID NOT NULL,
	maternal_patient_id UUID NOT NULL,
	birth_outcome_id UUID NOT NULL,
	newborn_patient_id UUID NOT NULL,
	linked_by VARCHAR(120) NOT NULL,
	linked_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	idempotency_key UUID NOT NULL,
	simulation_only BOOLEAN DEFAULT true NOT NULL,
	record_status VARCHAR(30) DEFAULT 'current' NOT NULL,
	entered_in_error_at TIMESTAMP WITH TIME ZONE,
	entered_in_error_by VARCHAR(120),
	entered_in_error_reason TEXT,
	PRIMARY KEY (id),
	CONSTRAINT ck_newborn_link_record_status CHECK (record_status IN ('current', 'entered_in_error')),
	CONSTRAINT ck_newborn_link_correction_metadata CHECK ((record_status = 'entered_in_error' AND entered_in_error_at IS NOT NULL AND entered_in_error_by IS NOT NULL AND length(trim(entered_in_error_by)) > 0 AND entered_in_error_reason IS NOT NULL AND length(trim(entered_in_error_reason)) > 0) OR (record_status <> 'entered_in_error' AND entered_in_error_at IS NULL AND entered_in_error_by IS NULL AND entered_in_error_reason IS NULL)),
	CONSTRAINT fk_newborn_link_outcome_owner FOREIGN KEY(maternal_patient_id, birth_outcome_id) REFERENCES public.birth_outcomes (patient_id, id) ON DELETE RESTRICT ON UPDATE RESTRICT,
	CONSTRAINT uq_newborn_link_request UNIQUE (maternal_patient_id, idempotency_key),
	CONSTRAINT ck_newborn_link_not_mother CHECK (maternal_patient_id <> newborn_patient_id),
	CONSTRAINT ck_newborn_link_recorder CHECK (length(trim(linked_by)) > 0),
	CONSTRAINT ck_newborn_link_simulation CHECK (simulation_only),
	CONSTRAINT fk_newborn_link_patient FOREIGN KEY(newborn_patient_id) REFERENCES public.patients (id) ON DELETE RESTRICT ON UPDATE RESTRICT
)
""",
)


INDEX_SQL = (
    r"""
CREATE INDEX ix_delivery_patient_created ON public.delivery_episodes (patient_id, created_at)
""",
    r"""
CREATE INDEX ix_delivery_pregnancy_status ON public.delivery_episodes (pregnancy_id, status)
""",
    r"""
CREATE UNIQUE INDEX uq_delivery_current_pregnancy ON public.delivery_episodes (pregnancy_id) WHERE status <> 'entered_in_error'
""",
    r"""
CREATE INDEX ix_outcome_patient_birth ON public.birth_outcomes (patient_id, birth_at)
""",
    r"""
CREATE INDEX ix_outcome_pregnancy_birth ON public.birth_outcomes (pregnancy_id, birth_at)
""",
    r"""
CREATE UNIQUE INDEX uq_outcome_birth_order ON public.birth_outcomes (delivery_id, birth_order) WHERE record_status = 'current'
""",
    r"""
CREATE UNIQUE INDEX uq_outcome_fetus ON public.birth_outcomes (fetus_id) WHERE record_status = 'current'
""",
    r"""
CREATE UNIQUE INDEX uq_newborn_link_outcome ON public.newborn_links (birth_outcome_id) WHERE record_status = 'current'
""",
    r"""
CREATE UNIQUE INDEX uq_newborn_link_patient ON public.newborn_links (newborn_patient_id) WHERE record_status = 'current'
""",
)


INSTALL_SQL = (
    r"""
CREATE FUNCTION public.wardlight_delivery_episodes_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Permanent delivery record deletion is prohibited'
                    USING ERRCODE = '23514';
            END IF;

            IF OLD.status = 'entered_in_error' THEN
                RAISE EXCEPTION
                    'Historical delivery records are immutable'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
 OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
 OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
 OR NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key
 OR NEW.recorded_by IS DISTINCT FROM OLD.recorded_by
 OR NEW.created_at IS DISTINCT FROM OLD.created_at
 OR NEW.simulation_only IS DISTINCT FROM OLD.simulation_only THEN
                RAISE EXCEPTION
                    'Delivery record identity cannot be reassigned'
                    USING ERRCODE = '23514';
            END IF;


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


            IF NEW.status = 'entered_in_error' THEN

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
                        'status',
                        'entered_in_error_at',
                        'entered_in_error_by',
                        'entered_in_error_reason',
                        'updated_at'
                    ]::text[]
                ) IS DISTINCT FROM (
                    to_jsonb(OLD)
                    - ARRAY[
                        'status',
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


            NEW.updated_at = CURRENT_TIMESTAMP;


            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_delivery_episodes_guard
        BEFORE UPDATE OR DELETE
        ON public.delivery_episodes
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_delivery_episodes_guard()
""",
    r"""
CREATE FUNCTION public.wardlight_birth_outcomes_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Permanent delivery record deletion is prohibited'
                    USING ERRCODE = '23514';
            END IF;

            IF OLD.record_status = 'entered_in_error' THEN
                RAISE EXCEPTION
                    'Historical delivery records are immutable'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
 OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
 OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
 OR NEW.delivery_id IS DISTINCT FROM OLD.delivery_id
 OR NEW.fetus_id IS DISTINCT FROM OLD.fetus_id
 OR NEW.birth_order IS DISTINCT FROM OLD.birth_order
 OR NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key
 OR NEW.recorded_by IS DISTINCT FROM OLD.recorded_by
 OR NEW.created_at IS DISTINCT FROM OLD.created_at
 OR NEW.simulation_only IS DISTINCT FROM OLD.simulation_only THEN
                RAISE EXCEPTION
                    'Delivery record identity cannot be reassigned'
                    USING ERRCODE = '23514';
            END IF;


            IF OLD.record_status IS DISTINCT FROM NEW.record_status
               AND NOT (
                   OLD.record_status = 'current'
                   AND NEW.record_status = 'entered_in_error'
               )
            THEN
                RAISE EXCEPTION
                    'Invalid historical record transition'
                    USING ERRCODE = '23514';
            END IF;


            IF NEW.record_status = 'entered_in_error' THEN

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
                        'record_status',
                        'entered_in_error_at',
                        'entered_in_error_by',
                        'entered_in_error_reason',
                        'updated_at'
                    ]::text[]
                ) IS DISTINCT FROM (
                    to_jsonb(OLD)
                    - ARRAY[
                        'record_status',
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


            NEW.updated_at = CURRENT_TIMESTAMP;


            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_birth_outcomes_guard
        BEFORE UPDATE OR DELETE
        ON public.birth_outcomes
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_birth_outcomes_guard()
""",
    r"""
CREATE FUNCTION public.wardlight_newborn_links_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'Permanent delivery record deletion is prohibited'
                    USING ERRCODE = '23514';
            END IF;

            IF OLD.record_status = 'entered_in_error' THEN
                RAISE EXCEPTION
                    'Historical delivery records are immutable'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
 OR NEW.maternal_patient_id IS DISTINCT FROM OLD.maternal_patient_id
 OR NEW.birth_outcome_id IS DISTINCT FROM OLD.birth_outcome_id
 OR NEW.newborn_patient_id IS DISTINCT FROM OLD.newborn_patient_id
 OR NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key
 OR NEW.linked_by IS DISTINCT FROM OLD.linked_by
 OR NEW.linked_at IS DISTINCT FROM OLD.linked_at
 OR NEW.simulation_only IS DISTINCT FROM OLD.simulation_only THEN
                RAISE EXCEPTION
                    'Delivery record identity cannot be reassigned'
                    USING ERRCODE = '23514';
            END IF;


            IF OLD.record_status IS DISTINCT FROM NEW.record_status
               AND NOT (
                   OLD.record_status = 'current'
                   AND NEW.record_status = 'entered_in_error'
               )
            THEN
                RAISE EXCEPTION
                    'Invalid historical record transition'
                    USING ERRCODE = '23514';
            END IF;


            IF NEW.record_status = 'entered_in_error' THEN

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
                        'record_status',
                        'entered_in_error_at',
                        'entered_in_error_by',
                        'entered_in_error_reason',
                        'updated_at'
                    ]::text[]
                ) IS DISTINCT FROM (
                    to_jsonb(OLD)
                    - ARRAY[
                        'record_status',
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



            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_newborn_links_guard
        BEFORE UPDATE OR DELETE
        ON public.newborn_links
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_newborn_links_guard()
""",
    r"""
CREATE FUNCTION public.wardlight_delivery_episodes_relationship_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN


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
                    FROM public.birth_outcomes AS outcome
                    WHERE outcome.delivery_id = OLD.id
                      AND outcome.record_status = 'current'
                ) THEN
                    RAISE EXCEPTION
                        'Delivery has current birth outcomes'
                        USING ERRCODE = '23514';
                END IF;
            END IF;


            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_delivery_episodes_relationship_guard
        BEFORE INSERT OR UPDATE
        ON public.delivery_episodes
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_delivery_episodes_relationship_guard()
""",
    r"""
CREATE FUNCTION public.wardlight_birth_outcomes_relationship_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN


            IF TG_OP = 'INSERT' THEN

                IF NEW.record_status <> 'current' THEN
                    RAISE EXCEPTION
                        'New outcome must be current'
                        USING ERRCODE = '23514';
                END IF;

                PERFORM 1
                FROM public.delivery_episodes AS delivery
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
                    FROM public.newborn_links AS link
                    WHERE link.birth_outcome_id = OLD.id
                      AND link.record_status = 'current'
                ) THEN
                    RAISE EXCEPTION
                        'Birth outcome has current newborn links'
                        USING ERRCODE = '23514';
                END IF;
            END IF;


            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_birth_outcomes_relationship_guard
        BEFORE INSERT OR UPDATE
        ON public.birth_outcomes
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_birth_outcomes_relationship_guard()
""",
    r"""
CREATE FUNCTION public.wardlight_newborn_links_relationship_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $wardlight$
        BEGIN


            IF TG_OP = 'INSERT' THEN

                IF NEW.record_status <> 'current' THEN
                    RAISE EXCEPTION
                        'New newborn link must be current'
                        USING ERRCODE = '23514';
                END IF;

                PERFORM 1
                FROM public.birth_outcomes AS outcome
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


            RETURN NEW;

        END;
        $wardlight$
""",
    r"""
CREATE TRIGGER trg_newborn_links_relationship_guard
        BEFORE INSERT OR UPDATE
        ON public.newborn_links
        FOR EACH ROW
        EXECUTE FUNCTION public.wardlight_newborn_links_relationship_guard()
""",
)


REMOVE_SQL = (
    r"""
DROP TRIGGER IF EXISTS trg_newborn_links_relationship_guard ON public.newborn_links
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_newborn_links_relationship_guard()
""",
    r"""
DROP TRIGGER IF EXISTS trg_birth_outcomes_relationship_guard ON public.birth_outcomes
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_birth_outcomes_relationship_guard()
""",
    r"""
DROP TRIGGER IF EXISTS trg_delivery_episodes_relationship_guard ON public.delivery_episodes
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_delivery_episodes_relationship_guard()
""",
    r"""
DROP TRIGGER IF EXISTS trg_newborn_links_guard ON public.newborn_links
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_newborn_links_guard()
""",
    r"""
DROP TRIGGER IF EXISTS trg_birth_outcomes_guard ON public.birth_outcomes
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_birth_outcomes_guard()
""",
    r"""
DROP TRIGGER IF EXISTS trg_delivery_episodes_guard ON public.delivery_episodes
""",
    r"""
DROP FUNCTION IF EXISTS public.wardlight_delivery_episodes_guard()
""",
)


def _execute(statement):
    """Execute frozen SQL without interpreting PostgreSQL parameters."""

    statement = statement.strip()

    escaped = re.sub(
        r"(?<![:\\]):(?=\w)",
        r"\\:",
        statement,
    )

    op.execute(sa.text(escaped))


def _require_postgresql():

    if op.get_context().dialect.name != "postgresql":
        raise RuntimeError(
            "Delivery migration requires PostgreSQL."
        )


def upgrade():

    _require_postgresql()

    for statement in TABLE_SQL:
        _execute(statement)

    for statement in INDEX_SQL:
        _execute(statement)

    for statement in INSTALL_SQL:
        _execute(statement)


def downgrade():

    _require_postgresql()

    _execute(
        """
        LOCK TABLE
            public.delivery_episodes,
            public.birth_outcomes,
            public.newborn_links
        IN ACCESS EXCLUSIVE MODE
        """
    )

    _execute(
        """
        DO $wardlight_downgrade$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM public.delivery_episodes
            ) OR EXISTS (
                SELECT 1 FROM public.birth_outcomes
            ) OR EXISTS (
                SELECT 1 FROM public.newborn_links
            ) THEN
                RAISE EXCEPTION
                    'Delivery downgrade blocked because records exist';
            END IF;
        END
        $wardlight_downgrade$
        """
    )

    for statement in REMOVE_SQL:
        _execute(statement)

    _execute("DROP TABLE public.newborn_links")
    _execute("DROP TABLE public.birth_outcomes")
    _execute("DROP TABLE public.delivery_episodes")
