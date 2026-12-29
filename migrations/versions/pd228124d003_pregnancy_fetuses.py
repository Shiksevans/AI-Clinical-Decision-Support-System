"""Create persistent fetal identities."""

from uuid import uuid4
from alembic import op
import sqlalchemy as sa

revision = 'pd228124d003'
down_revision = 'pd228124d002'
branch_labels = None
depends_on = None

metadata = sa.MetaData()

sa.Table(
    "pregnancy_episodes",
    metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
)


pregnancy_fetuses = sa.Table(
    "pregnancy_fetuses",
    metadata,

    sa.Column(
        "id",
        sa.Uuid(),
        primary_key=True,
        default=uuid4,
    ),

    sa.Column(
        "pregnancy_id",
        sa.Uuid(),
        sa.ForeignKey(
            "pregnancy_episodes.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    ),

    sa.Column(
        "fetus_number",
        sa.Integer(),
        nullable=False,
    ),

    sa.Column(
        "identifier_label",
        sa.String(80),
        nullable=False,
    ),

    sa.Column(
        "identification_notes",
        sa.Text(),
        nullable=True,
    ),

    sa.Column(
        "status",
        sa.String(30),
        nullable=False,
    ),

    sa.Column(
        "identified_on",
        sa.Date(),
        nullable=True,
    ),

    sa.Column(
        "recorded_by",
        sa.String(120),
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
        server_default=sa.true(),
    ),

    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),

    sa.Column(
        "updated_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    ),

    sa.CheckConstraint(
        "fetus_number >= 1",
        name="ck_fetus_positive_number",
    ),

    sa.CheckConstraint(
        "length(trim(identifier_label)) > 0",
        name="ck_fetus_label",
    ),

    sa.CheckConstraint(
        "length(trim(recorded_by)) > 0",
        name="ck_fetus_recorder",
    ),

    sa.CheckConstraint(
        "status IN "
        "('active', 'delivered', 'ended', 'entered_in_error')",
        name="ck_fetus_status",
    ),

    sa.CheckConstraint(
        "simulation_only",
        name="ck_fetus_simulation",
    ),

    sa.UniqueConstraint(
        "pregnancy_id",
        "fetus_number",
        name="uq_fetus_pregnancy_number",
    ),

    sa.UniqueConstraint(
        "pregnancy_id",
        "id",
        name="uq_fetus_pregnancy_identity",
    ),
)

sa.Index(
    "uq_fetus_pregnancy_label",
    pregnancy_fetuses.c.pregnancy_id,
    sa.func.lower(
        sa.func.trim(
            pregnancy_fetuses.c.identifier_label
        )
    ),
    unique=True,
)

sa.Index(
    "ix_fetus_pregnancy_status",
    pregnancy_fetuses.c.pregnancy_id,
    pregnancy_fetuses.c.status,
)



def upgrade():

    connection = op.get_bind()

    pregnancy_fetuses.create(
        bind=connection,
        checkfirst=False,
    )

    if connection.dialect.name == "postgresql":

        op.execute("""
            CREATE FUNCTION wardlight_fetus_identity_guard()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF NEW.id IS DISTINCT FROM OLD.id
                   OR NEW.pregnancy_id IS DISTINCT FROM OLD.pregnancy_id
                   OR NEW.fetus_number IS DISTINCT FROM OLD.fetus_number
                THEN
                    RAISE EXCEPTION
                        'Fetal identity fields cannot be reassigned'
                        USING ERRCODE = '23514';
                END IF;

                NEW.updated_at = CURRENT_TIMESTAMP;

                RETURN NEW;
            END;
            $$;
        """)

        op.execute("""
            CREATE TRIGGER trg_fetus_identity_guard
            BEFORE UPDATE ON pregnancy_fetuses
            FOR EACH ROW
            EXECUTE FUNCTION wardlight_fetus_identity_guard()
        """)


def downgrade():

    connection = op.get_bind()

    count = connection.scalar(
        sa.select(sa.func.count())
        .select_from(pregnancy_fetuses)
    )

    if count:

        raise RuntimeError(
            "Cannot downgrade populated fetal identity records."
        )

    if connection.dialect.name == "postgresql":

        op.execute("""
            DROP TRIGGER trg_fetus_identity_guard
            ON pregnancy_fetuses
        """)

        op.execute("""
            DROP FUNCTION wardlight_fetus_identity_guard()
        """)

    pregnancy_fetuses.drop(
        bind=connection,
        checkfirst=False,
    )
