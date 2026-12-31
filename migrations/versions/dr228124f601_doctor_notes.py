"""Simulation-only patient documentation."""
from alembic import op
import sqlalchemy as sa
revision="dr228124f601"
down_revision="cp228124f506"
branch_labels=depends_on=None

def upgrade():
    op.create_table("doctor_notes",
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id"),nullable=False),
    sa.Column("seq",sa.Integer,nullable=False),
    sa.Column("movement",sa.Integer,nullable=False),
    sa.Column("bed",sa.String(16)),
    sa.Column("kind",sa.String(30),nullable=False),
    sa.Column("fields",sa.JSON,nullable=False),
    sa.Column("author",sa.String(100),nullable=False),
    sa.Column("signer",sa.String(100),nullable=False),
    sa.Column("amends",sa.Uuid,sa.ForeignKey("doctor_notes.id"),unique=True),
    sa.Column("reason",sa.String(500)),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.UniqueConstraint("patient_id","seq"),
    sa.CheckConstraint("simulation_only AND seq>0 AND movement>=0 AND length(trim(author))>0 AND ((amends IS NULL AND reason IS NULL) OR (amends IS NOT NULL AND reason IS NOT NULL AND length(trim(reason))>0))",name="ck_doctor_note"),
    )
    op.execute("""CREATE FUNCTION wl_doctor_note() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Immutable documentation' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND OR NEW.seq<>(SELECT coalesce(max(seq),0)+1 FROM doctor_notes WHERE patient_id=NEW.patient_id)
        OR NEW.movement<>(SELECT coalesce(max(seq),0) FROM ward_movements WHERE patient_id=NEW.patient_id)
        OR NEW.bed IS DISTINCT FROM (SELECT bed FROM ward_occupancy WHERE patient_id=NEW.patient_id)
        OR (NEW.amends IS NOT NULL AND NOT EXISTS(SELECT FROM doctor_notes WHERE id=NEW.amends AND patient_id=NEW.patient_id AND kind=NEW.kind))
      THEN RAISE EXCEPTION 'Patient or chart conflict' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER wl_doctor_guard BEFORE INSERT OR UPDATE OR DELETE ON doctor_notes FOR EACH ROW EXECUTE FUNCTION wl_doctor_note()")
def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM doctor_notes) THEN RAISE EXCEPTION 'Preserve doctor notes'; END IF; END $$")
    op.drop_table("doctor_notes")
    op.execute("DROP FUNCTION wl_doctor_note()")
