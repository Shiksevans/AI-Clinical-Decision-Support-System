"""Simulation inventory and patient accounts."""
import sqlalchemy as sa
from alembic import op
revision="op228124f901"
down_revision="ak228124f803"
branch_labels=depends_on=None
def upgrade():
    op.create_table("simulation_operations",
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("seq",sa.Integer,nullable=False,unique=True),
    sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id")),
    sa.Column("actor",sa.String(100),nullable=False),
    sa.Column("detail",sa.JSON,nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only AND seq>0",name="ck_operations48"))

    op.execute("""CREATE FUNCTION wl_ledger48() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'Append only simulation ledger' USING ERRCODE='23514'; END $$""")
    op.execute("CREATE TRIGGER protect_ledger48 BEFORE UPDATE OR DELETE ON simulation_operations FOR EACH ROW EXECUTE FUNCTION wl_ledger48()")
def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS(SELECT FROM simulation_operations) THEN RAISE EXCEPTION 'Preserve existing ledger'; END IF; END $$")
    op.drop_table("simulation_operations")
    op.execute("DROP FUNCTION wl_ledger48()")
