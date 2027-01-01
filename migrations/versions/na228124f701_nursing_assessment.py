"""Simulation-only patient documentation."""
from alembic import op
import sqlalchemy as sa
revision="na228124f701"
down_revision="dr228124f601"
branch_labels=depends_on=None

def upgrade():
    op.create_table("nurse_assessments",
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id"),nullable=False),
    sa.Column("seq",sa.Integer,nullable=False),
    sa.Column("movement",sa.Integer,nullable=False),
    sa.Column("bed",sa.String(16),nullable=False),
    sa.Column("template",sa.String(16),nullable=False),
    sa.Column("signed",sa.Boolean,nullable=False),
    sa.Column("day",sa.Date,nullable=False),
    sa.Column("shift",sa.String(12),nullable=False),
    sa.Column("kind",sa.String(30),nullable=False),
    sa.Column("fields",sa.JSON,nullable=False),
    sa.Column("author",sa.String(100),nullable=False),
    sa.Column("signer",sa.String(100),nullable=False),
    sa.Column("amends",sa.Uuid,sa.ForeignKey("nurse_assessments.id"),unique=True),
    sa.Column("reason",sa.String(500)),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.UniqueConstraint("patient_id","seq"),
    sa.CheckConstraint("simulation_only AND seq>0 AND movement>=0 AND length(trim(author))>0 AND ((amends IS NULL AND reason IS NULL) OR (amends IS NOT NULL AND reason IS NOT NULL AND length(trim(reason))>0))",name="ck_assessment28"),
    )
    op.execute("""CREATE FUNCTION wl_assessment28() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Immutable documentation' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND OR NEW.seq<>(SELECT coalesce(max(seq),0)+1 FROM nurse_assessments WHERE patient_id=NEW.patient_id)
        OR NEW.movement<>(SELECT coalesce(max(seq),0) FROM ward_movements WHERE patient_id=NEW.patient_id)
        OR NEW.bed IS DISTINCT FROM (SELECT bed FROM ward_occupancy WHERE patient_id=NEW.patient_id)
        OR (NEW.amends IS NOT NULL AND NOT EXISTS(SELECT FROM nurse_assessments WHERE id=NEW.amends AND patient_id=NEW.patient_id AND kind=NEW.kind AND movement=NEW.movement AND template=NEW.template AND (NOT signed OR NEW.signed)))
      THEN RAISE EXCEPTION 'Patient or chart conflict' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER wl_assessment_guard BEFORE INSERT OR UPDATE OR DELETE ON nurse_assessments FOR EACH ROW EXECUTE FUNCTION wl_assessment28()")
def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM nurse_assessments) THEN RAISE EXCEPTION 'Preserve nursing assessments'; END IF; END $$")
    op.drop_table("nurse_assessments")
    op.execute("DROP FUNCTION wl_assessment28()")
