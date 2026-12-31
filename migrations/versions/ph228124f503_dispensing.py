"""Simulation dose dispensing and administration guard."""
import sqlalchemy as sa
from alembic import op
revision="ph228124f503"
down_revision="rx228124f502"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_dispenses",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("slot",sa.Uuid,sa.ForeignKey("ward_medication_log.id"),nullable=False,unique=True),
        sa.Column("patient_id",sa.Uuid,nullable=False),
        sa.Column("movement",sa.Integer,nullable=False),
        sa.Column("pharmacist",sa.String(100),nullable=False),
        sa.Column("batch",sa.String(80),nullable=False),
        sa.Column("issued",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
        sa.CheckConstraint("simulation_only AND length(trim(batch))>0 AND length(trim(pharmacist))>0",name="ck_dispense"),
    )
    op.execute("""
    CREATE FUNCTION wl_issue_check() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Permanent issue history' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND OR NOT EXISTS(SELECT FROM ward_occupancy WHERE patient_id=NEW.patient_id)
        OR NEW.movement IS DISTINCT FROM (SELECT max(seq) FROM ward_movements WHERE patient_id=NEW.patient_id)
        OR NOT EXISTS(SELECT FROM ward_medication_log WHERE id=NEW.slot AND patient_id=NEW.patient_id AND kind='order'
          AND movement>=(SELECT max(seq) FROM ward_movements WHERE patient_id=NEW.patient_id AND action='admit'))
        OR EXISTS(SELECT FROM ward_medication_log WHERE target=NEW.slot)
        THEN RAISE EXCEPTION 'Order unavailable' USING ERRCODE='23514'; END IF;
      NEW.issued:=clock_timestamp();
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_issue_guard BEFORE INSERT OR UPDATE OR DELETE ON ward_dispenses FOR EACH ROW EXECUTE FUNCTION wl_issue_check()")
    op.execute("""
    CREATE FUNCTION wl_given_check() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE root_id uuid;
    BEGIN
      IF NEW.kind='given' THEN
        WITH RECURSIVE chain AS (
          SELECT id,target,kind FROM ward_medication_log WHERE id=NEW.target AND patient_id=NEW.patient_id
          UNION
          SELECT m.id,m.target,m.kind FROM ward_medication_log m JOIN chain c ON m.id=c.target WHERE m.patient_id=NEW.patient_id
        ) SELECT id INTO root_id FROM chain WHERE kind='order';
        IF NOT EXISTS(SELECT FROM ward_dispenses WHERE slot=root_id AND patient_id=NEW.patient_id)
          THEN RAISE EXCEPTION 'Dispense first' USING ERRCODE='23514'; END IF;
      END IF;
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_pharmacy_guard BEFORE INSERT ON ward_medication_log FOR EACH ROW EXECUTE FUNCTION wl_given_check()")


def downgrade():
    op.execute("LOCK TABLE ward_medication_log,ward_dispenses IN ACCESS EXCLUSIVE MODE")
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM ward_dispenses) THEN RAISE EXCEPTION 'Preserve issues'; END IF; END; $$")
    op.execute("DROP TRIGGER wl_pharmacy_guard ON ward_medication_log")
    op.drop_table("ward_dispenses")
    op.execute("DROP FUNCTION wl_given_check()")
    op.execute("DROP FUNCTION wl_issue_check()")
