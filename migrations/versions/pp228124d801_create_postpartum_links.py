"""Create permanent simulation-only postpartum observation links.

Revision ID: pp228124d801
Revises: dl228124d701

Historical migration definitions remain independent of
application model imports.

Downgrade requires an empty postpartum linkage table.
"""

from alembic import op
import sqlalchemy as sa


revision = "pp228124d801"
down_revision = "dl228124d701"
branch_labels = None
depends_on = None


def upgrade():

    op.create_unique_constraint(
        "uq_maternity_panel_postpartum_owner",
        "maternity_panels",
        [
            "patient_id",
            "pregnancy_id",
            "id",
            "subject_type",
        ],
    )

    op.create_table(
        "postpartum_links",

        sa.Column(
            "id",
            sa.Uuid(),
            nullable=False,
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
            "delivery_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "panel_id",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "subject_type",
            sa.String(12),
            nullable=False,
            server_default=sa.text("'maternal'"),
        ),

        sa.Column(
            "idempotency_key",
            sa.Uuid(),
            nullable=False,
        ),

        sa.Column(
            "simulation_only",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.PrimaryKeyConstraint("id"),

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
    )

    op.create_index(
        "ix_postpartum_delivery_created",
        "postpartum_links",
        ["delivery_id", "created_at"],
    )

    op.create_index(
        "ix_postpartum_patient_pregnancy",
        "postpartum_links",
        ["patient_id", "pregnancy_id"],
    )


def downgrade():

    connection = op.get_bind()

    # Prevent concurrent inserts between the empty-table
    # verification and removal of the linkage table.

    connection.execute(
        sa.text(
            "LOCK TABLE postpartum_links "
            "IN ACCESS EXCLUSIVE MODE"
        )
    )

    existing = connection.execute(
        sa.text(
            "SELECT EXISTS "
            "(SELECT 1 FROM postpartum_links)"
        )
    ).scalar_one()

    if existing:
        raise RuntimeError(
            "Postpartum downgrade refused: "
            "existing observation links would be lost."
        )

    op.drop_index(
        "ix_postpartum_patient_pregnancy",
        table_name="postpartum_links",
    )

    op.drop_index(
        "ix_postpartum_delivery_created",
        table_name="postpartum_links",
    )

    op.drop_table("postpartum_links")

    op.drop_constraint(
        "uq_maternity_panel_postpartum_owner",
        "maternity_panels",
        type_="unique",
    )