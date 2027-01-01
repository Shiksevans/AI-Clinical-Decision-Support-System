"""Administrative capacity and simulation visit locations."""
import sqlalchemy as sa
from alembic import op
revision="cp228124f506"
down_revision="du228124f505"
branch_labels=depends_on=None

def change(rule):
    op.drop_constraint("ck_bed_event","ward_bed_events",type_="check")
    op.create_check_constraint("ck_bed_event","ward_bed_events",rule)

def upgrade():
    op.create_table("ward_capacity",
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("unit",sa.String(16),nullable=False),
    sa.Column("actor",sa.String(120),nullable=False),
    sa.Column("detail",sa.JSON,nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only",name="ck_capacity_sim"),
    )
    change("simulation_only AND seq>0 AND state IN ('available','cleaning','maintenance','reserved','inactive') AND length(trim(reason))>0 AND length(trim(recorder))>0")
    op.execute("""
    CREATE OR REPLACE FUNCTION wl_visit_check() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE clinics text[] := ARRAY['DENT', 'ENT', 'EYE', 'REN', 'PT', 'GOP'];
    BEGIN
      clinics:=clinics||ARRAY(SELECT DISTINCT unit FROM ward_beds WHERE left(unit,3)='XOP');
      IF TG_TABLE_NAME='ward_movements' THEN
        IF NEW.action='transfer' AND (split_part(NEW.origin,'-',1)=ANY(clinics)) IS DISTINCT FROM
          (split_part(NEW.destination,'-',1)=ANY(clinics)) THEN
          RAISE EXCEPTION 'Close current encounter first' USING ERRCODE='23514';
        END IF;
      ELSE
        IF EXISTS(SELECT FROM ward_medication_log WHERE id=NEW.target AND kind='collected') THEN
          RAISE EXCEPTION 'Collection is final' USING ERRCODE='23514';
        END IF;
        IF NEW.kind='collected' AND NOT EXISTS(
          SELECT FROM ward_occupancy o JOIN ward_medication_log m ON m.patient_id=o.patient_id
          JOIN ward_dispenses d ON d.slot=m.id AND d.patient_id=m.patient_id
          WHERE o.patient_id=NEW.patient_id AND split_part(o.bed,'-',1)=ANY(clinics)
          AND m.id=NEW.target AND m.kind='order') THEN
          RAISE EXCEPTION 'Dispensed outpatient order required' USING ERRCODE='23514';
        END IF;
      END IF;
      RETURN NEW;
    END $$""")
    op.execute("""CREATE FUNCTION wl_capacity_fixed() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'Capacity history is permanent' USING ERRCODE='23514'; END $$""")
    for table in ("ward_capacity","ward_beds"):
        op.execute(f"CREATE TRIGGER wl_fixed_{table} BEFORE DELETE OR UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION wl_capacity_fixed()")

def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM ward_capacity) THEN
    RAISE EXCEPTION 'Cannot remove capacity history'; END IF; END $$""")
    for table in ("ward_capacity","ward_beds"):
        op.execute(f"DROP TRIGGER wl_fixed_{table} ON {table}")
    op.execute("DROP FUNCTION wl_capacity_fixed()")
    op.execute("""
    CREATE OR REPLACE FUNCTION wl_visit_check() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE clinics text[] := ARRAY['DENT', 'ENT', 'EYE', 'REN', 'PT', 'GOP'];
    BEGIN
      IF TG_TABLE_NAME='ward_movements' THEN
        IF NEW.action='transfer' AND (split_part(NEW.origin,'-',1)=ANY(clinics)) IS DISTINCT FROM
          (split_part(NEW.destination,'-',1)=ANY(clinics)) THEN
          RAISE EXCEPTION 'Close current encounter first' USING ERRCODE='23514';
        END IF;
      ELSE
        IF EXISTS(SELECT FROM ward_medication_log WHERE id=NEW.target AND kind='collected') THEN
          RAISE EXCEPTION 'Collection is final' USING ERRCODE='23514';
        END IF;
        IF NEW.kind='collected' AND NOT EXISTS(
          SELECT FROM ward_occupancy o JOIN ward_medication_log m ON m.patient_id=o.patient_id
          JOIN ward_dispenses d ON d.slot=m.id AND d.patient_id=m.patient_id
          WHERE o.patient_id=NEW.patient_id AND split_part(o.bed,'-',1)=ANY(clinics)
          AND m.id=NEW.target AND m.kind='order') THEN
          RAISE EXCEPTION 'Dispensed outpatient order required' USING ERRCODE='23514';
        END IF;
      END IF;
      RETURN NEW;
    END $$""")
    change("simulation_only AND seq>0 AND state IN ('available','cleaning','maintenance','reserved') AND length(trim(reason))>0 AND length(trim(recorder))>0")
    op.drop_table("ward_capacity")
