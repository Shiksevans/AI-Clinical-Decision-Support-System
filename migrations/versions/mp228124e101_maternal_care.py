"""Append-only simulation maternal care events."""
import sqlalchemy as sa
from alembic import op

revision = "mp228124e101"
down_revision = "nc228124e001"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "maternal_care",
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
    op.execute("""
    CREATE FUNCTION wl_mcare_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      RAISE EXCEPTION 'Care history is immutable' USING ERRCODE='23514';
    END;
    $$
    """)
    op.execute("CREATE TRIGGER wl_mcare_protect BEFORE UPDATE OR DELETE ON maternal_care FOR EACH ROW EXECUTE FUNCTION wl_mcare_immutable()")


def downgrade():
    op.execute("LOCK TABLE maternal_care IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM maternal_care) THEN
      RAISE EXCEPTION 'Cannot discard maternal care history'; END IF; END; $$""")
    op.drop_table("maternal_care")
    op.execute("DROP FUNCTION wl_mcare_immutable()")
