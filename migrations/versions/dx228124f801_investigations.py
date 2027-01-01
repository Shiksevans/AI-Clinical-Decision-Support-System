"""Simulation laboratory and imaging order history."""
from alembic import op
import sqlalchemy as sa
revision="dx228124f801"
down_revision="na228124f701"
branch_labels=depends_on=None

def upgrade():
    op.create_table("investigation_events",
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("request_id",sa.Uuid,sa.ForeignKey("doctor_notes.id"),nullable=False),
    sa.Column("seq",sa.Integer,nullable=False),
    sa.Column("action",sa.String(16),nullable=False),
    sa.Column("author",sa.String(100),nullable=False),
    sa.Column("signer",sa.String(120),nullable=False),
    sa.Column("detail",sa.String(6000),nullable=False),
    sa.Column("specimen",sa.String(64),unique=True),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.UniqueConstraint("request_id","seq"),
    sa.CheckConstraint("simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(detail))>0 AND ((action='Collected')=(specimen IS NOT NULL))",name="ck_sim_investigation"),
    )
    op.execute("""CREATE FUNCTION wl_diagnostic_check() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE mode30 text; prev text; num integer;
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Immutable event' USING ERRCODE='23514'; END IF;
      SELECT fields->>'Type' INTO mode30 FROM doctor_notes WHERE id=NEW.request_id AND kind='Investigation request' AND simulation_only FOR UPDATE;
      IF mode30 IS NULL OR mode30 NOT IN ('Imaging','Laboratory') THEN RAISE EXCEPTION 'Invalid order' USING ERRCODE='23514'; END IF;
      SELECT seq,action INTO num,prev FROM investigation_events WHERE request_id=NEW.request_id ORDER BY seq DESC LIMIT 1;
      IF NEW.seq<>coalesce(num,0)+1 OR NOT coalesce((
        (num IS NULL AND NEW.action='Ordered') OR
        (prev='Ordered' AND (NEW.action='Cancelled' OR (mode30='Laboratory' AND NEW.action='Collected') OR (mode30='Imaging' AND NEW.action='Performed'))) OR
        (prev='Collected' AND NEW.action='Received') OR
        (prev IN ('Performed','Received','Returned') AND NEW.action='Report') OR
        (prev='Report' AND NEW.action IN ('Verified','Returned'))),false)
      THEN RAISE EXCEPTION 'Invalid transition' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER wl_dx_guard BEFORE INSERT OR UPDATE OR DELETE ON investigation_events FOR EACH ROW EXECUTE FUNCTION wl_diagnostic_check()")
def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM investigation_events) THEN RAISE EXCEPTION 'Preserve diagnostic history'; END IF; END $$")
    op.drop_table("investigation_events")
    op.execute("DROP FUNCTION wl_diagnostic_check()")
