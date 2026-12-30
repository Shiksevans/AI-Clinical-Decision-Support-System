"""Permanent simulation-only postpartum observation linkage."""

from uuid import uuid4

import sqlalchemy as sa

from app.database import Base
from app.models.delivery import DeliveryEpisode
from app.models.maternity_observation import MaternityPanel


# The composite identity supports database-enforced ownership
# between a postpartum linkage and its maternity panel.

_panel_table = MaternityPanel.__table__

if not any(
    constraint.name == "uq_maternity_panel_postpartum_owner"
    for constraint in _panel_table.constraints
):
    _panel_table.append_constraint(
        sa.UniqueConstraint(
            "patient_id",
            "pregnancy_id",
            "id",
            "subject_type",
            name="uq_maternity_panel_postpartum_owner",
        )
    )


class PostpartumLink(Base):
    """Associate one maternal observation with its original delivery."""

    __tablename__ = "postpartum_links"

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

    panel_id = sa.Column(
        sa.Uuid(),
        nullable=False,
    )

    subject_type = sa.Column(
        sa.String(12),
        nullable=False,
        default="maternal",
        server_default=sa.text("'maternal'"),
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

    __table_args__ = (

        sa.ForeignKeyConstraint(
            ["patient_id", "pregnancy_id", "delivery_id"],
            [
                "delivery_episodes.patient_id",
                "delivery_episodes.pregnancy_id",
                "delivery_episodes.id",
            ],
            name="fk_postpartum_delivery_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.ForeignKeyConstraint(
            [
                "patient_id",
                "pregnancy_id",
                "panel_id",
                "subject_type",
            ],
            [
                "maternity_panels.patient_id",
                "maternity_panels.pregnancy_id",
                "maternity_panels.id",
                "maternity_panels.subject_type",
            ],
            name="fk_postpartum_panel_owner",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),

        sa.UniqueConstraint(
            "panel_id",
            name="uq_postpartum_panel",
        ),

        sa.UniqueConstraint(
            "delivery_id",
            "idempotency_key",
            name="uq_postpartum_request",
        ),

        sa.CheckConstraint(
            "subject_type = 'maternal'",
            name="ck_postpartum_maternal",
        ),

        sa.CheckConstraint(
            "simulation_only",
            name="ck_postpartum_simulation",
        ),

        sa.Index(
            "ix_postpartum_delivery_created",
            "delivery_id",
            "created_at",
        ),

        sa.Index(
            "ix_postpartum_patient_pregnancy",
            "patient_id",
            "pregnancy_id",
        ),
    )