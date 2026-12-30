"""Create simulation-only neonatal records linked to original newborn registration."""
import sqlalchemy as sa
from alembic import op

revision = "ne228124d901"
down_revision = "pp228124d803"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "neonatal_observations",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("link_id", sa.Uuid, sa.ForeignKey("newborn_links.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_by", sa.String(120), nullable=False),
        sa.Column("readings", sa.JSON, nullable=False),
        sa.Column("simulation_only", sa.Boolean, nullable=False),
        sa.CheckConstraint("simulation_only", name="ck_neonatal_simulation"),
        sa.CheckConstraint("length(trim(recorded_by)) > 0", name="ck_neonatal_recorder"),
        sa.CheckConstraint("json_typeof(readings) = 'object' AND CAST(readings AS jsonb) <> CAST('{}' AS jsonb)", name="ck_neonatal_content"),
    )
    op.create_index("ix_neonatal_history", "neonatal_observations", ["link_id","observed_at","id"])
    op.execute("""
    CREATE FUNCTION wl_neonatal_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_OP <> 'INSERT' THEN
            RAISE EXCEPTION 'Neonatal records are immutable' USING ERRCODE='23514';
        END IF;
        PERFORM 1 FROM newborn_links l
        JOIN birth_outcomes o ON o.id=l.birth_outcome_id AND o.patient_id=l.maternal_patient_id
        JOIN delivery_episodes d ON d.id=o.delivery_id
        JOIN patients p ON p.id=l.newborn_patient_id
        WHERE l.id=NEW.link_id AND l.record_status='current' AND o.record_status='current'
        AND d.status='completed' AND o.outcome_code='live_birth'
        AND l.simulation_only AND d.simulation_only AND o.simulation_only AND p.is_active
        AND isfinite(NEW.observed_at) AND NEW.observed_at BETWEEN o.birth_at AND clock_timestamp()
        FOR UPDATE OF d,o,l;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Invalid neonatal context or time' USING ERRCODE='23514';
        END IF;
        RETURN NEW;
    END; $$""")
    op.execute("""CREATE TRIGGER trg_neonatal_guard BEFORE INSERT OR UPDATE OR DELETE
                  ON neonatal_observations FOR EACH ROW EXECUTE FUNCTION wl_neonatal_guard()""")


def downgrade():
    op.execute("LOCK TABLE neonatal_observations IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS(SELECT 1 FROM neonatal_observations)")):
        raise RuntimeError("Cannot remove existing neonatal observations")
    op.drop_table("neonatal_observations")
    op.execute("DROP FUNCTION wl_neonatal_guard()")
