"""Simulation bed availability history."""
import sqlalchemy as sa
from alembic import op
revision="bd228124f302"
down_revision="wu228124f301"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_bed_events",
        sa.Column("code",sa.String(16),sa.ForeignKey("ward_beds.code"),primary_key=True),
        sa.Column("seq",sa.Integer,primary_key=True),
        sa.Column("state",sa.String(16),nullable=False),
        sa.Column("recorder",sa.String(120),nullable=False),
        sa.Column("reason",sa.String(500),nullable=False),
        sa.Column("changed",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.CheckConstraint("simulation_only AND seq>0 AND state IN ('available','cleaning','maintenance','reserved') AND length(trim(reason))>0 AND length(trim(recorder))>0",name="ck_bed_event"),
    )
    op.execute("""
    CREATE FUNCTION wl_check_bed() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE target_code text; last_state text; last_seq integer;
    BEGIN
      IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Immutable bed log' USING ERRCODE='23514'; END IF;
      IF TG_TABLE_NAME='ward_movements' THEN
        target_code:=NEW.destination;
        IF target_code IS NULL THEN RETURN NEW; END IF;
      ELSE
        target_code:=NEW.code;
      END IF;
      PERFORM 1 FROM ward_beds WHERE code=target_code FOR UPDATE;
      IF NOT FOUND THEN RAISE EXCEPTION 'Missing bed' USING ERRCODE='23503'; END IF;
      SELECT state,seq INTO last_state,last_seq FROM ward_bed_events WHERE code=target_code ORDER BY seq DESC LIMIT 1;
      IF TG_TABLE_NAME='ward_movements' THEN
        IF coalesce(last_state,'available')<>'available' THEN
          RAISE EXCEPTION 'Bed blocked' USING ERRCODE='23514';
        END IF;
      ELSE
        IF NEW.seq<>coalesce(last_seq,0)+1 OR NEW.state=coalesce(last_state,'available')
           OR EXISTS(SELECT FROM ward_occupancy WHERE bed=target_code) THEN
          RAISE EXCEPTION 'Bed state conflict' USING ERRCODE='23514';
        END IF;
        NEW.changed:=clock_timestamp();
      END IF;
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_bed_log BEFORE INSERT OR UPDATE OR DELETE ON ward_bed_events FOR EACH ROW EXECUTE FUNCTION wl_check_bed()")
    op.execute("CREATE TRIGGER wl_bed_admission BEFORE INSERT ON ward_movements FOR EACH ROW EXECUTE FUNCTION wl_check_bed()")


def downgrade():
    op.execute("LOCK TABLE ward_movements,ward_bed_events IN ACCESS EXCLUSIVE MODE")
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM ward_bed_events) THEN RAISE EXCEPTION 'Cannot remove bed history'; END IF; END; $$")
    op.execute("DROP TRIGGER wl_bed_admission ON ward_movements")
    op.drop_table("ward_bed_events")
    op.execute("DROP FUNCTION wl_check_bed()")
