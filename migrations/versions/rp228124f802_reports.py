"""Structured simulation reports and synthetic images."""
from alembic import op
import sqlalchemy as sa
revision="rp228124f802"
down_revision="dx228124f801"
branch_labels=depends_on=None
def upgrade():
    op.create_table("diagnostic_reports",
    sa.Column("event_id",sa.Uuid,sa.ForeignKey("investigation_events.id"),primary_key=True),
    sa.Column("payload",sa.JSON,nullable=False),
    sa.Column("image",sa.LargeBinary),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only AND (image IS NULL OR octet_length(image)<=16000000)",name="ck_sim_report"),
    )
    op.execute("""CREATE FUNCTION wl_report_check() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Immutable report' USING ERRCODE='23514'; END IF;
      IF NOT EXISTS(SELECT FROM investigation_events e JOIN doctor_notes n ON n.id=e.request_id
        WHERE e.id=NEW.event_id AND e.action='Report' AND e.simulation_only AND n.simulation_only
        AND (NEW.image IS NULL OR n.fields->>'Type'='Imaging')
        AND NOT EXISTS(SELECT FROM investigation_events later WHERE later.request_id=e.request_id AND later.seq>e.seq))
      THEN RAISE EXCEPTION 'Invalid report owner' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER wl_report_guard BEFORE INSERT OR UPDATE OR DELETE ON diagnostic_reports FOR EACH ROW EXECUTE FUNCTION wl_report_check()")
def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM diagnostic_reports) THEN RAISE EXCEPTION 'Preserve structured reports'; END IF; END $$")
    op.drop_table("diagnostic_reports")
    op.execute("DROP FUNCTION wl_report_check()")
