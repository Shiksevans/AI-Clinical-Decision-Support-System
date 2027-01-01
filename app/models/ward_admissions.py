import sqlalchemy as sa
from app.database import Base

beds = sa.Table("ward_beds", Base.metadata,
    sa.Column("code",sa.String(16),primary_key=True),
    sa.Column("unit",sa.String(16),nullable=False),
    sa.Column("label",sa.String(80),nullable=False),
    sa.Column("department",sa.String(80),nullable=False),
)
moves = sa.Table("ward_movements", Base.metadata,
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
occupancy = sa.Table("ward_occupancy", Base.metadata,
    sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id",ondelete="RESTRICT"),primary_key=True),
    sa.Column("bed",sa.String(16),sa.ForeignKey("ward_beds.code",ondelete="RESTRICT"),nullable=False,unique=True),
    sa.Column("admitted_at",sa.DateTime(timezone=True),nullable=False),
    sa.Column("moved_at",sa.DateTime(timezone=True),nullable=False),
)

bed_events = sa.Table("ward_bed_events", Base.metadata,
    sa.Column("code",sa.String(16),sa.ForeignKey("ward_beds.code"),primary_key=True),
    sa.Column("seq",sa.Integer,primary_key=True),
    sa.Column("state",sa.String(16),nullable=False),
    sa.Column("recorder",sa.String(120),nullable=False),
    sa.Column("reason",sa.String(500),nullable=False),
    sa.Column("changed",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only AND seq>0 AND state IN ('available','cleaning','maintenance','reserved','inactive') AND length(trim(reason))>0 AND length(trim(recorder))>0",name="ck_bed_event"),
)

nursing = sa.Table("ward_nursing", Base.metadata,
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("patient_id",sa.Uuid,nullable=False),
    sa.Column("movement",sa.Integer,nullable=False),
    sa.Column("seq",sa.Integer,nullable=False),
    sa.Column("kind",sa.String(16),nullable=False),
    sa.Column("shift",sa.String(12),nullable=False),
    sa.Column("day",sa.Date,nullable=False),
    sa.Column("author",sa.String(100),nullable=False),
    sa.Column("body",sa.String(2000),nullable=False),
    sa.Column("background",sa.String(2000)),
    sa.Column("assessment",sa.String(2000)),
    sa.Column("recommendation",sa.String(2000)),
    sa.Column("due",sa.DateTime(timezone=True)),
    sa.Column("target",sa.Uuid,sa.ForeignKey("ward_nursing.id"),unique=True),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
    sa.UniqueConstraint("patient_id","seq",name="uq_nursing_seq"),
    sa.CheckConstraint("""simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(body))>0
        AND kind IN ('assign','note','task','observation','sbar','complete','cancel')
        AND shift IN ('Morning','Afternoon','Night')
        AND (kind IN ('task','observation'))=(due IS NOT NULL)
        AND (kind IN ('complete','cancel'))=(target IS NOT NULL)
        AND ((kind='sbar' AND coalesce(length(trim(background)),0)>0 AND coalesce(length(trim(assessment)),0)>0
          AND coalesce(length(trim(recommendation)),0)>0) OR
          (kind<>'sbar' AND background IS NULL AND assessment IS NULL AND recommendation IS NULL))""",name="ck_nursing_event"),
)

med_log = sa.Table("ward_medication_log", Base.metadata,
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("patient_id",sa.Uuid,nullable=False),
    sa.Column("movement",sa.Integer,nullable=False),
    sa.Column("seq",sa.Integer,nullable=False),
    sa.Column("kind",sa.String(15),nullable=False),
    sa.Column("agent",sa.String(80)),
    sa.Column("quantity",sa.Integer),
    sa.Column("route",sa.String(50)),
    sa.Column("due",sa.DateTime(timezone=True)),
    sa.Column("target",sa.Uuid,sa.ForeignKey("ward_medication_log.id"),unique=True),
    sa.Column("author",sa.String(100),nullable=False),
    sa.Column("note",sa.String(1000),nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
    sa.UniqueConstraint("patient_id","seq",name="uq_med_seq"),
    sa.CheckConstraint("""simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(note))>0
      AND kind IN ('order','allergy','retract','given','collected','withheld','refused','missed','cancelled')
      AND ((kind IN ('order','allergy') AND target IS NULL AND coalesce(length(trim(agent)),0)>0)
         OR (kind NOT IN ('order','allergy') AND target IS NOT NULL AND agent IS NULL))
      AND ((kind='order' AND agent IN ('Amoxicillin', 'Ampicillin', 'Azithromycin', 'Cefalexin', 'Ceftriaxone', 'Ciprofloxacin', 'Doxycycline', 'Gentamicin', 'Metronidazole', 'Vancomycin', 'Paracetamol', 'Ibuprofen', 'Diclofenac', 'Fluconazole', 'Nystatin', 'Aciclovir', 'Oseltamivir', 'Amlodipine', 'Enalapril', 'Losartan', 'Metformin', 'Gliclazide', 'Ondansetron', 'Metoclopramide', 'Cetirizine', 'Loratadine', 'Omeprazole', 'Pantoprazole', 'Salbutamol', 'Ipratropium', 'Demo A', 'Demo B', 'Demo C', 'Demo D') AND quantity IS NOT NULL AND quantity BETWEEN 1 AND 999
            AND coalesce(length(trim(route)),0)>0 AND due IS NOT NULL)
         OR (kind<>'order' AND quantity IS NULL AND route IS NULL AND due IS NULL))""",name="ck_demo_medication"),
)

rx_events = sa.Table("ward_rx_events", Base.metadata,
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

dispenses = sa.Table("ward_dispenses", Base.metadata,
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("slot",sa.Uuid,sa.ForeignKey("ward_medication_log.id"),nullable=False,unique=True),
    sa.Column("patient_id",sa.Uuid,nullable=False),
    sa.Column("movement",sa.Integer,nullable=False),
    sa.Column("pharmacist",sa.String(100),nullable=False),
    sa.Column("batch",sa.String(80),nullable=False),
    sa.Column("issued",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.ForeignKeyConstraint(["patient_id","movement"],["ward_movements.patient_id","ward_movements.seq"]),
    sa.CheckConstraint("simulation_only AND length(trim(batch))>0 AND length(trim(pharmacist))>0",name="ck_dispense"),
)

capacity=sa.Table("ward_capacity",Base.metadata,
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("unit",sa.String(16),nullable=False),
    sa.Column("actor",sa.String(120),nullable=False),
    sa.Column("detail",sa.JSON,nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only",name="ck_capacity_sim"),
)

notes=sa.Table("doctor_notes",Base.metadata,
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

assessments=sa.Table("nurse_assessments",Base.metadata,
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

investigations=sa.Table("investigation_events",Base.metadata,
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

report_data=sa.Table("diagnostic_reports",Base.metadata,
    sa.Column("event_id",sa.Uuid,sa.ForeignKey("investigation_events.id"),primary_key=True),
    sa.Column("payload",sa.JSON,nullable=False),
    sa.Column("image",sa.LargeBinary),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only AND (image IS NULL OR octet_length(image)<=16000000)",name="ck_sim_report"),
)

receipts33=sa.Table("diagnostic_receipts",Base.metadata,
    sa.Column("event_id",sa.Uuid,sa.ForeignKey("investigation_events.id"),primary_key=True),
    sa.Column("role",sa.String(10),primary_key=True),sa.Column("signer",sa.String(120),nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.CheckConstraint("role IN ('Doctor','Nurse')",name="ck_receipt_role"))

ledger48=sa.Table("simulation_operations",Base.metadata,
    sa.Column("id",sa.Uuid,primary_key=True),
    sa.Column("seq",sa.Integer,nullable=False,unique=True),
    sa.Column("patient_id",sa.Uuid,sa.ForeignKey("patients.id")),
    sa.Column("actor",sa.String(100),nullable=False),
    sa.Column("detail",sa.JSON,nullable=False),
    sa.Column("created",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
    sa.Column("simulation_only",sa.Boolean,nullable=False),
    sa.CheckConstraint("simulation_only AND seq>0",name="ck_operations48"))
