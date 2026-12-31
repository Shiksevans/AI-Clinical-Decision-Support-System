"""Store simulation result acknowledgements by role."""
from alembic import op
revision="ak228124f803"
down_revision="rp228124f802"
def upgrade():
    op.execute("""CREATE TABLE diagnostic_receipts (
    event_id uuid REFERENCES investigation_events(id),role varchar(10),signer varchar(120) NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(event_id,role),
    CONSTRAINT ck_receipt_role CHECK(role IN ('Doctor','Nurse')))""")
    op.execute("""CREATE FUNCTION protect_receipt33() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
    IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Immutable receipt'; END IF;
    IF NOT EXISTS(SELECT 1 FROM investigation_events WHERE id=NEW.event_id AND simulation_only AND action='Verified')
    THEN RAISE EXCEPTION 'Expected verified simulation event'; END IF;
    RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER wl_receipt_guard BEFORE INSERT OR UPDATE OR DELETE ON diagnostic_receipts FOR EACH ROW EXECUTE FUNCTION protect_receipt33()")
def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM diagnostic_receipts LIMIT 1").first():raise RuntimeError("Preserve existing receipts")
    op.drop_table("diagnostic_receipts")
    op.execute("DROP FUNCTION protect_receipt33()")
