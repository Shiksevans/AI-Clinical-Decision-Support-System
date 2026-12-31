"""Simulation nursing workflow."""
import sqlalchemy as sa
from alembic import op
revision="ns228124f401"
down_revision="bd228124f302"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_nursing",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("patient_id",sa.Uuid,nullable=False),
        sa.Column("movement",sa.Integer,nullable=False),
        sa.Column("seq",sa.Integer,nullable=False),
        sa.Column("kind",sa.String(16),nullable=False),
        sa.Column("shift",sa.String(12),nullable=False),
        sa.Column("day",sa.Date,nullable=False),
        sa.Column("author",sa.String(100),nullable=False),
        sa.Column("body",sa.String(2000),nullable=False),
        sa.Column("background",sa.String(2000)),
        sa.Column("assessment",sa.String(2000)),
        sa.Column("recommendation",sa.String(2000)),
        sa.Column("due",sa.DateTime(timezone=True)),
        sa.Column("target",sa.Uuid,sa.ForeignKey("ward_nursing.id"),unique=True),
        sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
        sa.UniqueConstraint("patient_id","seq",name="uq_nursing_seq"),
        sa.CheckConstraint("""simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(body))>0
            AND kind IN ('assign','note','task','observation','sbar','complete','cancel')
            AND shift IN ('Morning','Afternoon','Night')
            AND (kind IN ('task','observation'))=(due IS NOT NULL)
            AND (kind IN ('complete','cancel'))=(target IS NOT NULL)
            AND ((kind='sbar' AND coalesce(length(trim(background)),0)>0 AND coalesce(length(trim(assessment)),0)>0
              AND coalesce(length(trim(recommendation)),0)>0) OR
              (kind<>'sbar' AND background IS NULL AND assessment IS NULL AND recommendation IS NULL))""",name="ck_nursing_event"),
    )
    op.execute("""
    CREATE FUNCTION wl_nursing_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE current_move integer; current_bed text; current_seq integer;
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Permanent history' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND THEN RAISE EXCEPTION 'Inactive patient' USING ERRCODE='23514'; END IF;
      SELECT seq,destination INTO current_move,current_bed FROM ward_movements
        WHERE patient_id=NEW.patient_id ORDER BY seq DESC LIMIT 1;
      SELECT coalesce(max(seq),0) INTO current_seq FROM ward_nursing WHERE patient_id=NEW.patient_id;
      IF NEW.movement IS DISTINCT FROM current_move OR NEW.seq<>current_seq+1 OR
        NOT EXISTS(SELECT FROM ward_occupancy WHERE patient_id=NEW.patient_id AND bed=current_bed)
        THEN RAISE EXCEPTION 'Stale nursing record' USING ERRCODE='23514'; END IF;
      IF NEW.target IS NOT NULL AND NOT EXISTS(
        SELECT FROM ward_nursing n WHERE n.id=NEW.target AND n.patient_id=NEW.patient_id
        AND n.kind IN ('task','observation') AND n.movement >=
        (SELECT max(seq) FROM ward_movements WHERE patient_id=NEW.patient_id AND action='admit'))
        THEN RAISE EXCEPTION 'Invalid nursing task' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_nursing_check BEFORE INSERT OR UPDATE OR DELETE ON ward_nursing FOR EACH ROW EXECUTE FUNCTION wl_nursing_guard()")


def downgrade():
    op.execute("LOCK TABLE ward_nursing IN ACCESS EXCLUSIVE MODE")
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM ward_nursing) THEN RAISE EXCEPTION 'Preserve nursing history'; END IF; END; $$")
    op.drop_table("ward_nursing")
    op.execute("DROP FUNCTION wl_nursing_guard()")
