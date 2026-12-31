"""Simulation hospital units, admissions and bed occupancy."""
import sqlalchemy as sa
from alembic import op
revision="wu228124f301"
down_revision="fu228124e201"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_beds",
        sa.Column("code",sa.String(16),primary_key=True),
        sa.Column("unit",sa.String(16),nullable=False),
        sa.Column("label",sa.String(80),nullable=False),
        sa.Column("department",sa.String(80),nullable=False),
    )
    op.create_table("ward_movements",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("seq",sa.Integer,nullable=False),
        sa.Column("action",sa.String(12),nullable=False),
        sa.Column("origin",sa.String(16),sa.ForeignKey("ward_beds.code",ondelete="RESTRICT")),
        sa.Column("destination",sa.String(16),sa.ForeignKey("ward_beds.code",ondelete="RESTRICT")),
        sa.Column("recorded_by",sa.String(120),nullable=False),
        sa.Column("reason",sa.String(500),nullable=False),
        sa.Column("at_time",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.UniqueConstraint("patient_id","seq",name="uq_ward_sequence"),
        sa.CheckConstraint("simulation_only AND seq>0 AND length(trim(recorded_by))>0 AND length(trim(reason))>0",name="ck_ward_demo"),
        sa.CheckConstraint("(action='admit' AND origin IS NULL AND destination IS NOT NULL) OR (action='transfer' AND origin IS NOT NULL AND destination IS NOT NULL AND origin<>destination) OR (action='discharge' AND origin IS NOT NULL AND destination IS NULL)",name="ck_ward_action"),
    )
    op.create_table("ward_occupancy",
        sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("bed",sa.String(16),sa.ForeignKey("ward_beds.code",ondelete="RESTRICT"),nullable=False,unique=True),
        sa.Column("admitted_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("moved_at",sa.DateTime(timezone=True),nullable=False),
    )
    units = [
        ("ED","Emergency","Emergency department",10),
        ("MEDM","Medicine","Male medical ward",16),
        ("MEDF","Medicine","Female medical ward",16),
        ("SUR","Surgery","Surgical ward",12),
        ("MAT","Maternity","Maternity ward",12),
        ("LAB","Maternity","Labour ward",12),
        ("PN","Maternity","Postnatal ward",12),
        ("NBU","Newborn care","Newborn unit",12),
        ("NICU","Newborn care","Neonatal ICU",6),
        ("PAED","Paediatrics","Paediatric ward",12),
        ("ICU","Critical care","Intensive care",8),
        ("HDU","Critical care","High dependency",8),
        ("ISO","Medicine","Isolation ward",6),
        ("OT","Surgery","Theatre recovery",4),
        ("OPD","Outpatient","Day observation",8),
    ]
    op.bulk_insert(sa.table("ward_beds",*[sa.column(k,sa.String()) for k in ("code","unit","department","label")]),
                   [dict(code=f"{unit}-{i:02}",unit=unit,department=dep,label=label)
                    for unit,dep,label,n in units for i in range(1,n+1)])
    op.execute("""
    CREATE FUNCTION wl_ward_change() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE previous_seq integer; active_flag boolean;
    BEGIN
      IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Movement history is permanent' USING ERRCODE='23514';
      END IF;
      SELECT is_active INTO active_flag FROM patients WHERE id=NEW.patient_id FOR UPDATE;
      IF NOT FOUND OR (NEW.action <> 'discharge' AND active_flag IS NOT TRUE) THEN
        RAISE EXCEPTION 'Patient unavailable' USING ERRCODE='23514';
      END IF;
      SELECT coalesce(max(seq),0) INTO previous_seq FROM ward_movements WHERE patient_id=NEW.patient_id;
      IF NEW.seq <> previous_seq+1 THEN
        RAISE EXCEPTION 'Stale movement' USING ERRCODE='23514';
      END IF;
      NEW.at_time := clock_timestamp();
      IF NEW.action='admit' THEN
        INSERT INTO ward_occupancy(patient_id,bed,admitted_at,moved_at)
        VALUES(NEW.patient_id,NEW.destination,NEW.at_time,NEW.at_time);
      ELSIF NEW.action='transfer' THEN
        UPDATE ward_occupancy SET bed=NEW.destination,moved_at=NEW.at_time WHERE patient_id=NEW.patient_id AND bed=NEW.origin;
        IF NOT FOUND THEN RAISE EXCEPTION 'Stale bed' USING ERRCODE='23514'; END IF;
      ELSIF NEW.action='discharge' THEN
        DELETE FROM ward_occupancy WHERE patient_id=NEW.patient_id AND bed=NEW.origin;
        IF NOT FOUND THEN RAISE EXCEPTION 'Stale bed' USING ERRCODE='23514'; END IF;
      END IF;
      RETURN NEW;
    END; $$
    """)
    op.execute("CREATE TRIGGER wl_ward_change_guard BEFORE INSERT OR UPDATE OR DELETE ON ward_movements FOR EACH ROW EXECUTE FUNCTION wl_ward_change()")
    op.execute("""
    CREATE FUNCTION wl_ward_projection() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF pg_trigger_depth() < 2 THEN RAISE EXCEPTION 'Use ward movements' USING ERRCODE='23514'; END IF;
      IF TG_OP='DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END; $$
    """)
    op.execute("CREATE TRIGGER wl_ward_projection_guard BEFORE INSERT OR UPDATE OR DELETE ON ward_occupancy FOR EACH ROW EXECUTE FUNCTION wl_ward_projection()")


def downgrade():
    op.execute("LOCK TABLE ward_movements,ward_occupancy IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM ward_movements) OR EXISTS(SELECT FROM ward_occupancy)
                  THEN RAISE EXCEPTION 'Cannot discard ward admissions'; END IF; END; $$""")
    op.drop_table("ward_occupancy")
    op.drop_table("ward_movements")
    op.drop_table("ward_beds")
    op.execute("DROP FUNCTION wl_ward_change()")
    op.execute("DROP FUNCTION wl_ward_projection()")
