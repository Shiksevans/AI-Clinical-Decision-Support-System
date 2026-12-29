"""Persistent synthetic fetal identities."""

from uuid import uuid4
import sqlalchemy as sa
from app.database import Base


from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement


class _FetalLabelKey(FunctionElement):
    """Render normalized fetal labels for each database dialect."""

    type = sa.String()
    inherit_cache = True


@compiles(_FetalLabelKey)
def _compile_fetal_label_default(
    element,
    compiler,
    **kwargs,
):
    column = list(element.clauses)[0]

    return (
        "lower(trim("
        + compiler.process(column, **kwargs)
        + "))"
    )


@compiles(_FetalLabelKey, "postgresql")
def _compile_fetal_label_postgresql(
    element,
    compiler,
    **kwargs,
):
    column = list(element.clauses)[0]

    return (
        "lower(TRIM(BOTH FROM "
        + compiler.process(column, **kwargs)
        + "))"
    )


metadata = Base.metadata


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
    _FetalLabelKey(
        pregnancy_fetuses.c.identifier_label
    ),
    unique=True,
)

sa.Index(
    "ix_fetus_pregnancy_status",
    pregnancy_fetuses.c.pregnancy_id,
    pregnancy_fetuses.c.status,
)



class PregnancyFetus(Base):
    """One persistent fetal identity within a pregnancy."""

    __table__ = pregnancy_fetuses
