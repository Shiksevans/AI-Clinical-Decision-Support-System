"""Append-only simulated medication events."""
import sqlalchemy as sa
from alembic import op
revision="em228124f501"
down_revision="ns228124f401"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_medication_log",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("patient_id",sa.Uuid,nullable=False),
        sa.Column("movement",sa.Integer,nullable=False),
        sa.Column("seq",sa.Integer,nullable=False),
        sa.Column("kind",sa.String(15),nullable=False),
        sa.Column("agent",sa.String(80)),
        sa.Column("quantity",sa.Integer),
        sa.Column("route",sa.String(50)),
        sa.Column("due",sa.DateTime(timezone=True)),
        sa.Column("target",sa.Uuid,sa.ForeignKey("ward_medication_log.id"),unique=True),
        sa.Column("author",sa.String(100),nullable=False),
        sa.Column("note",sa.String(1000),nullable=False),
        sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
        sa.UniqueConstraint("patient_id","seq",name="uq_med_seq"),
        sa.CheckConstraint("""simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(note))>0
          AND kind IN ('order','allergy','retract','given','withheld','refused','missed','cancelled')
          AND ((kind IN ('order','allergy') AND target IS NULL AND coalesce(length(trim(agent)),0)>0)
             OR (kind NOT IN ('order','allergy') AND target IS NOT NULL AND agent IS NULL))
          AND ((kind='order' AND agent IN ('Demo A','Demo B','Demo C','Demo D') AND quantity IS NOT NULL AND quantity BETWEEN 1 AND 999
                AND coalesce(length(trim(route)),0)>0 AND due IS NOT NULL)
             OR (kind<>'order' AND quantity IS NULL AND route IS NULL AND due IS NULL))""",name="ck_demo_medication"),
    )
    op.execute("""
    CREATE FUNCTION wl_med_event() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE mv integer; stay integer; latest integer; parent record;
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Immutable record' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND THEN RAISE EXCEPTION 'Inactive patient' USING ERRCODE='23514'; END IF;
      SELECT max(seq),max(seq) FILTER(WHERE action='admit') INTO mv,stay FROM ward_movements WHERE patient_id=NEW.patient_id;
      SELECT coalesce(max(seq),0) INTO latest FROM ward_medication_log WHERE patient_id=NEW.patient_id;
      IF NEW.seq<>latest+1 OR NEW.movement IS DISTINCT FROM mv OR stay IS NULL OR
        NOT EXISTS(SELECT FROM ward_occupancy WHERE patient_id=NEW.patient_id)
        THEN RAISE EXCEPTION 'Stale admission or chart' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      IF NEW.kind='order' AND (NOT isfinite(NEW.due) OR NEW.due<NEW.created)
        THEN RAISE EXCEPTION 'Future slot required' USING ERRCODE='23514'; END IF;
      IF NEW.target IS NOT NULL THEN
        SELECT * INTO parent FROM ward_medication_log WHERE id=NEW.target AND patient_id=NEW.patient_id;
        IF NOT FOUND OR (NEW.kind='retract' AND parent.kind<>'allergy') OR
          (NEW.kind<>'retract' AND (parent.kind IN ('allergy','retract','cancelled') OR parent.movement<stay))
          THEN RAISE EXCEPTION 'Invalid event target' USING ERRCODE='23514'; END IF;
        IF NEW.kind='missed' THEN
          WHILE parent.kind<>'order' LOOP
            SELECT * INTO STRICT parent FROM ward_medication_log WHERE id=parent.target;
          END LOOP;
          IF parent.due>NEW.created THEN RAISE EXCEPTION 'Slot not due' USING ERRCODE='23514'; END IF;
        END IF;
      END IF;
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_med_guard BEFORE INSERT OR UPDATE OR DELETE ON ward_medication_log FOR EACH ROW EXECUTE FUNCTION wl_med_event()")


def downgrade():
    op.execute("LOCK TABLE ward_medication_log IN ACCESS EXCLUSIVE MODE")
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM ward_medication_log) THEN RAISE EXCEPTION 'Keep history'; END IF; END; $$")
    op.drop_table("ward_medication_log")
    op.execute("DROP FUNCTION wl_med_event()")
