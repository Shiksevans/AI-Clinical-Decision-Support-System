"""Simulation observations are attributed to one permanent newborn link."""
import sqlalchemy as sa
from app.database import Base

observations = sa.Table(
    "neonatal_observations", Base.metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column("link_id", sa.Uuid, sa.ForeignKey("newborn_links.id", ondelete="RESTRICT"), nullable=False),
    sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("recorded_by", sa.String(120), nullable=False),
    sa.Column("readings", sa.JSON, nullable=False),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.CheckConstraint("simulation_only", name="ck_neonatal_simulation"),
    sa.CheckConstraint("length(trim(recorded_by)) > 0", name="ck_neonatal_recorder"),
    sa.CheckConstraint("json_typeof(readings) = 'object' AND CAST(readings AS jsonb) <> CAST('{}' AS jsonb)", name="ck_neonatal_content").ddl_if(dialect="postgresql"),
    sa.Index("ix_neonatal_history", "link_id", "observed_at", "id"),
)
