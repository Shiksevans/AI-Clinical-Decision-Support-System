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

care_events = sa.Table(
    "neonatal_care", Base.metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column("link_id", sa.Uuid, sa.ForeignKey("newborn_links.id", ondelete="RESTRICT"), nullable=False),
    sa.Column("seq", sa.Integer, nullable=False),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("at_time", sa.DateTime(timezone=True), nullable=False),
    sa.Column("recorded_by", sa.String(120), nullable=False),
    sa.Column("notes", sa.String(2000), nullable=False),
    sa.Column("location", sa.String(160)),
    sa.Column("feeding", sa.String(500)),
    sa.Column("follow_up", sa.DateTime(timezone=True)),
    sa.Column("target", sa.Uuid),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.UniqueConstraint("link_id","seq",name="uq_care_seq"),
    sa.UniqueConstraint("link_id","id",name="uq_care_event"),
    sa.ForeignKeyConstraint(["link_id","target"],["neonatal_care.link_id","neonatal_care.id"],name="fk_care_target"),
    sa.CheckConstraint("simulation_only AND seq > 0 AND length(trim(notes)) > 0 AND length(trim(recorded_by)) > 0",name="ck_care_identity"),
    sa.CheckConstraint("kind IN ('admit','care','transfer','discharge','void') AND (kind='void')=(target IS NOT NULL)",name="ck_care_kind"),
    sa.CheckConstraint("(kind IN ('admit','transfer','discharge'))=(location IS NOT NULL) AND (location IS NULL OR length(trim(location))>0)",name="ck_care_location"),
    sa.CheckConstraint("follow_up IS NULL OR (kind='discharge' AND follow_up>at_time)",name="ck_care_follow"),
)

maternal_events = sa.Table(
    "maternal_care", Base.metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column("delivery_id", sa.Uuid, sa.ForeignKey("delivery_episodes.id", ondelete="RESTRICT"), nullable=False),
    sa.Column("seq", sa.Integer, nullable=False),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("at_time", sa.DateTime(timezone=True), nullable=False),
    sa.Column("recorded_by", sa.String(120), nullable=False),
    sa.Column("notes", sa.String(2000), nullable=False),
    sa.Column("location", sa.String(160)),
    sa.Column("feeding", sa.String(500)),
    sa.Column("follow_up", sa.DateTime(timezone=True)),
    sa.Column("target", sa.Uuid),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.UniqueConstraint("delivery_id","seq",name="uq_mcare_seq"),
    sa.UniqueConstraint("delivery_id","id",name="uq_mcare_event"),
    sa.ForeignKeyConstraint(["delivery_id","target"],["maternal_care.delivery_id","maternal_care.id"],name="fk_mcare_target"),
    sa.CheckConstraint("simulation_only AND seq > 0 AND length(trim(notes)) > 0 AND length(trim(recorded_by)) > 0",name="ck_mcare_identity"),
    sa.CheckConstraint("kind IN ('admit','care','transfer','discharge','void') AND (kind='void')=(target IS NOT NULL)",name="ck_mcare_kind"),
    sa.CheckConstraint("(kind IN ('admit','transfer','discharge'))=(location IS NOT NULL) AND (location IS NULL OR length(trim(location))>0)",name="ck_mcare_location"),
    sa.CheckConstraint("follow_up IS NULL OR (kind='discharge' AND follow_up>at_time)",name="ck_mcare_follow"),
)
