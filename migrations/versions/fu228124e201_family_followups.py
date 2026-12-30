"""Append-only simulation family follow-up events."""
import sqlalchemy as sa
from alembic import op

revision = "fu228124e201"
down_revision = "mp228124e101"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "family_followups",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("maternal_id",sa.Uuid,sa.ForeignKey("maternal_care.id",ondelete="RESTRICT")),
        sa.Column("newborn_id",sa.Uuid,sa.ForeignKey("neonatal_care.id",ondelete="RESTRICT")),
        sa.Column("seq",sa.Integer,nullable=False),
        sa.Column("action",sa.String(16),nullable=False),
        sa.Column("due",sa.DateTime(timezone=True),nullable=False),
        sa.Column("recorded_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("recorded_by",sa.String(120),nullable=False),
        sa.Column("notes",sa.String(2000),nullable=False),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.UniqueConstraint("maternal_id","seq",name="uq_follow_mother"),
        sa.UniqueConstraint("newborn_id","seq",name="uq_follow_newborn"),
        sa.CheckConstraint("(maternal_id IS NULL) <> (newborn_id IS NULL)",name="ck_follow_subject"),
        sa.CheckConstraint("simulation_only AND seq>0 AND length(trim(recorded_by))>0 AND length(trim(notes))>0",name="ck_follow_valid"),
        sa.CheckConstraint("action IN ('schedule','reschedule','cancel','miss','complete')",name="ck_follow_action"),
    )
    op.execute("""
    CREATE FUNCTION wl_follow_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      RAISE EXCEPTION 'Care history is immutable' USING ERRCODE='23514';
    END;
    $$
    """)
    op.execute("CREATE TRIGGER wl_follow_protect BEFORE UPDATE OR DELETE ON family_followups FOR EACH ROW EXECUTE FUNCTION wl_follow_immutable()")


def downgrade():
    op.execute("LOCK TABLE family_followups IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM family_followups) THEN
      RAISE EXCEPTION 'Cannot discard family follow-up history'; END IF; END; $$""")
    op.drop_table("family_followups")
    op.execute("DROP FUNCTION wl_follow_immutable()")
