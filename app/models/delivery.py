"""Simulation-only delivery and newborn linkage storage."""

from uuid import uuid4

import sqlalchemy as sa

from app.database import Base


class DeliveryEpisode(Base):
    """Maternal delivery documentation for one pregnancy."""

    __tablename__ = "delivery_episodes"

    id = sa.Column(
        sa.Uuid(),
        primary_key=True,
        default=uuid4,
    )

    patient_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    pregnancy_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    status = sa.Column(
        sa.String(30),
        nullable=False,
        default="draft",
        server_default=sa.text("'draft'"),
    )

    facility = sa.Column(
        sa.String(160),
        nullable=True,
    )

    started_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    completed_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    recorded_by = sa.Column(
        sa.String(120),
        nullable=False,
    )

    notes = sa.Column(
        sa.Text(),
        nullable=True,
    )

    idempotency_key = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    simulation_only = sa.Column(
        sa.Boolean(),
        nullable=False,
        default=True,
        server_default=sa.true(),
    )

    created_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    updated_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    )


    entered_in_error_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    entered_in_error_by = sa.Column(
        sa.String(120),
        nullable=True,
    )

    entered_in_error_reason = sa.Column(
        sa.Text(),
        nullable=True,
    )

    __table_args__ = (

        sa.CheckConstraint(
            "(status = 'entered_in_error' "
            "AND entered_in_error_at IS NOT NULL "
            "AND entered_in_error_by IS NOT NULL "
            "AND length(trim(entered_in_error_by)) > 0 "
            "AND entered_in_error_reason IS NOT NULL "
            "AND length(trim(entered_in_error_reason)) > 0) "
            "OR "
            "(status <> 'entered_in_error' "
            "AND entered_in_error_at IS NULL "
            "AND entered_in_error_by IS NULL "
            "AND entered_in_error_reason IS NULL)",
            name="ck_delivery_correction_metadata",
        ),


        sa.ForeignKeyConstraint(
            ["patient_id", "pregnancy_id"],
            ["pregnancy_episodes.patient_id", "pregnancy_episodes.id"],
            name="fk_delivery_pregnancy_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.UniqueConstraint(
            "patient_id",
            "pregnancy_id",
            "id",
            name="uq_delivery_owner_identity",
        ),

        sa.UniqueConstraint(
            "patient_id",
            "idempotency_key",
            name="uq_delivery_request",
        ),

        sa.CheckConstraint(
            "status IN ('draft', 'in_progress', "
            "'completed', 'entered_in_error')",
            name="ck_delivery_status",
        ),

        sa.CheckConstraint(
            "simulation_only",
            name="ck_delivery_simulation",
        ),

        sa.CheckConstraint(
            "length(trim(recorded_by)) > 0",
            name="ck_delivery_recorder",
        ),

        sa.CheckConstraint(
            "facility IS NULL OR length(trim(facility)) > 0",
            name="ck_delivery_facility",
        ),

        sa.CheckConstraint(
            "completed_at IS NULL OR "
            "(started_at IS NOT NULL AND completed_at >= started_at)",
            name="ck_delivery_time_order",
        ),

        sa.CheckConstraint(
            "status <> 'completed' OR completed_at IS NOT NULL",
            name="ck_delivery_completion_time",
        ),

        sa.CheckConstraint(
            "status <> 'in_progress' OR started_at IS NOT NULL",
            name="ck_delivery_start_time",
        ),

        sa.CheckConstraint(
            "status NOT IN ('draft', 'in_progress') "
            "OR completed_at IS NULL",
            name="ck_delivery_open_completion",
        ),

        sa.Index(
            "uq_delivery_current_pregnancy",
            "pregnancy_id",
            unique=True,
            postgresql_where=sa.text(
                "status <> 'entered_in_error'"
            ),
            sqlite_where=sa.text(
                "status <> 'entered_in_error'"
            ),
        ),

        sa.Index(
            "ix_delivery_patient_created",
            "patient_id",
            "created_at",
        ),

        sa.Index(
            "ix_delivery_pregnancy_status",
            "pregnancy_id",
            "status",
        ),
    )


class BirthOutcome(Base):
    """Individual fetal outcome within a delivery episode."""

    __tablename__ = "birth_outcomes"

    id = sa.Column(
        sa.Uuid(),
        primary_key=True,
        default=uuid4,
    )

    patient_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    pregnancy_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    delivery_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    fetus_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    birth_order = sa.Column(
        sa.Integer(),
        nullable=False,
    )

    birth_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    outcome_code = sa.Column(
        sa.String(60),
        nullable=True,
    )

    delivery_method_code = sa.Column(
        sa.String(60),
        nullable=True,
    )

    birth_weight_g = sa.Column(
        sa.Numeric(10, 2),
        nullable=True,
    )

    recorded_by = sa.Column(
        sa.String(120),
        nullable=False,
    )

    notes = sa.Column(
        sa.Text(),
        nullable=True,
    )

    idempotency_key = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    simulation_only = sa.Column(
        sa.Boolean(),
        nullable=False,
        default=True,
        server_default=sa.true(),
    )

    created_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    updated_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    )


    record_status = sa.Column(
        sa.String(30),
        nullable=False,
        default="current",
        server_default=sa.text("'current'"),
    )


    entered_in_error_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    entered_in_error_by = sa.Column(
        sa.String(120),
        nullable=True,
    )

    entered_in_error_reason = sa.Column(
        sa.Text(),
        nullable=True,
    )

    __table_args__ = (

        sa.CheckConstraint(
            "record_status IN ('current', 'entered_in_error')",
            name="ck_outcome_record_status",
        ),

        sa.CheckConstraint(
            "(record_status = 'entered_in_error' "
            "AND entered_in_error_at IS NOT NULL "
            "AND entered_in_error_by IS NOT NULL "
            "AND length(trim(entered_in_error_by)) > 0 "
            "AND entered_in_error_reason IS NOT NULL "
            "AND length(trim(entered_in_error_reason)) > 0) "
            "OR "
            "(record_status <> 'entered_in_error' "
            "AND entered_in_error_at IS NULL "
            "AND entered_in_error_by IS NULL "
            "AND entered_in_error_reason IS NULL)",
            name="ck_outcome_correction_metadata",
        ),


        sa.ForeignKeyConstraint(
            ["patient_id", "pregnancy_id", "delivery_id"],
            [
                "delivery_episodes.patient_id",
                "delivery_episodes.pregnancy_id",
                "delivery_episodes.id",
            ],
            name="fk_outcome_delivery_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.ForeignKeyConstraint(
            ["pregnancy_id", "fetus_id"],
            [
                "pregnancy_fetuses.pregnancy_id",
                "pregnancy_fetuses.id",
            ],
            name="fk_outcome_fetus_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.UniqueConstraint(
            "patient_id",
            "id",
            name="uq_outcome_maternal_identity",
        ),

        sa.Index(
            "uq_outcome_fetus",
            "fetus_id",
            unique=True,
            postgresql_where=sa.text(
                "record_status = 'current'"
            ),
            sqlite_where=sa.text(
                "record_status = 'current'"
            ),
        ),

        sa.Index(
            "uq_outcome_birth_order",
            "delivery_id",
            "birth_order",
            unique=True,
            postgresql_where=sa.text(
                "record_status = 'current'"
            ),
            sqlite_where=sa.text(
                "record_status = 'current'"
            ),
        ),

        sa.UniqueConstraint(
            "delivery_id",
            "idempotency_key",
            name="uq_outcome_request",
        ),

        sa.CheckConstraint(
            "birth_order >= 1",
            name="ck_outcome_positive_order",
        ),

        sa.CheckConstraint(
            "simulation_only",
            name="ck_outcome_simulation",
        ),

        sa.CheckConstraint(
            "length(trim(recorded_by)) > 0",
            name="ck_outcome_recorder",
        ),

        sa.CheckConstraint(
            "outcome_code IS NULL OR "
            "length(trim(outcome_code)) > 0",
            name="ck_outcome_code",
        ),

        sa.CheckConstraint(
            "delivery_method_code IS NULL OR "
            "length(trim(delivery_method_code)) > 0",
            name="ck_outcome_method",
        ),

        sa.CheckConstraint(
            "birth_weight_g IS NULL OR birth_weight_g > 0",
            name="ck_outcome_positive_weight",
        ),

        sa.Index(
            "ix_outcome_pregnancy_birth",
            "pregnancy_id",
            "birth_at",
        ),

        sa.Index(
            "ix_outcome_patient_birth",
            "patient_id",
            "birth_at",
        ),
    )


class NewbornLink(Base):
    """Controlled association of a birth outcome with a patient."""

    __tablename__ = "newborn_links"

    id = sa.Column(
        sa.Uuid(),
        primary_key=True,
        default=uuid4,
    )

    maternal_patient_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    birth_outcome_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    newborn_patient_id = sa.Column(
        sa.Uuid(),
        sa.ForeignKey(
            "patients.id",
            name="fk_newborn_link_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )

    linked_by = sa.Column(
        sa.String(120),
        nullable=False,
    )

    linked_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    idempotency_key = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    simulation_only = sa.Column(
        sa.Boolean(),
        nullable=False,
        default=True,
        server_default=sa.true(),
    )


    record_status = sa.Column(
        sa.String(30),
        nullable=False,
        default="current",
        server_default=sa.text("'current'"),
    )


    entered_in_error_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )

    entered_in_error_by = sa.Column(
        sa.String(120),
        nullable=True,
    )

    entered_in_error_reason = sa.Column(
        sa.Text(),
        nullable=True,
    )

    __table_args__ = (

        sa.CheckConstraint(
            "record_status IN ('current', 'entered_in_error')",
            name="ck_newborn_link_record_status",
        ),

        sa.CheckConstraint(
            "(record_status = 'entered_in_error' "
            "AND entered_in_error_at IS NOT NULL "
            "AND entered_in_error_by IS NOT NULL "
            "AND length(trim(entered_in_error_by)) > 0 "
            "AND entered_in_error_reason IS NOT NULL "
            "AND length(trim(entered_in_error_reason)) > 0) "
            "OR "
            "(record_status <> 'entered_in_error' "
            "AND entered_in_error_at IS NULL "
            "AND entered_in_error_by IS NULL "
            "AND entered_in_error_reason IS NULL)",
            name="ck_newborn_link_correction_metadata",
        ),


        sa.ForeignKeyConstraint(
            ["maternal_patient_id", "birth_outcome_id"],
            [
                "birth_outcomes.patient_id",
                "birth_outcomes.id",
            ],
            name="fk_newborn_link_outcome_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.Index(
            "uq_newborn_link_outcome",
            "birth_outcome_id",
            unique=True,
            postgresql_where=sa.text(
                "record_status = 'current'"
            ),
            sqlite_where=sa.text(
                "record_status = 'current'"
            ),
        ),

        sa.Index(
            "uq_newborn_link_patient",
            "newborn_patient_id",
            unique=True,
            postgresql_where=sa.text(
                "record_status = 'current'"
            ),
            sqlite_where=sa.text(
                "record_status = 'current'"
            ),
        ),

        sa.UniqueConstraint(
            "maternal_patient_id",
            "idempotency_key",
            name="uq_newborn_link_request",
        ),

        sa.CheckConstraint(
            "maternal_patient_id <> newborn_patient_id",
            name="ck_newborn_link_not_mother",
        ),

        sa.CheckConstraint(
            "length(trim(linked_by)) > 0",
            name="ck_newborn_link_recorder",
        ),

        sa.CheckConstraint(
            "simulation_only",
            name="ck_newborn_link_simulation",
        ),
    )