"""Simulation prescription change history."""
import sqlalchemy as sa
from alembic import op
revision="rx228124f502"
down_revision="em228124f501"
branch_labels=depends_on=None


def upgrade():
    op.create_table("ward_rx_events",
        sa.Column("id",sa.Uuid,primary_key=True),
        sa.Column("patient_id",sa.Uuid,nullable=False),
        sa.Column("movement",sa.Integer,nullable=False),
        sa.Column("seq",sa.Integer,nullable=False),
        sa.Column("action",sa.String(20),nullable=False),
        sa.Column("actor",sa.String(100),nullable=False),
        sa.Column("reason",sa.String(1000),nullable=False),
        sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column("request",sa.JSON,nullable=False),
        sa.Column("detail",sa.JSON,nullable=False),
        sa.Column("simulation_only",sa.Boolean,nullable=False),
        sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
        sa.UniqueConstraint("patient_id","seq",name="uq_rx_version"),
        sa.CheckConstraint("""simulation_only AND seq>0 AND length(trim(actor))>0 AND length(trim(reason))>0
          AND action IN ('prescribe','modify','hold','resume','discontinue','renew','acknowledge','reconcile')""",name="ck_rx_event"),
    )
    op.execute("""
    CREATE FUNCTION wl_rx_verify() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Permanent history' USING ERRCODE='23514'; END IF;
      PERFORM 1 FROM patients WHERE id=NEW.patient_id AND is_active FOR UPDATE;
      IF NOT FOUND OR NOT EXISTS(SELECT FROM ward_occupancy WHERE patient_id=NEW.patient_id)
        OR NEW.movement IS DISTINCT FROM (SELECT max(seq) FROM ward_movements WHERE patient_id=NEW.patient_id)
        OR NEW.seq<>(SELECT coalesce(max(seq),0)+1 FROM ward_rx_events WHERE patient_id=NEW.patient_id)
        THEN RAISE EXCEPTION 'Stale admission or version' USING ERRCODE='23514'; END IF;
      NEW.created:=clock_timestamp();
      RETURN NEW;
    END; $$""")
    op.execute("CREATE TRIGGER wl_rx_guard BEFORE INSERT OR DELETE OR UPDATE ON ward_rx_events FOR EACH ROW EXECUTE FUNCTION wl_rx_verify()")


def downgrade():
    op.execute("LOCK TABLE ward_rx_events IN ACCESS EXCLUSIVE MODE")
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM ward_rx_events) THEN RAISE EXCEPTION 'Preserve history'; END IF; END; $$")
    op.drop_table("ward_rx_events")
    op.execute("DROP FUNCTION wl_rx_verify()")
