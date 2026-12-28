"""Synthetic observations. No clinical interpretation or scoring."""
import sqlalchemy as sa
from uuid import uuid4
from app.database import Base

def define(metadata):
    col = sa.Column
    check = sa.CheckConstraint
    catalog = sa.Table(
        "ward_measurements", metadata,
        col("code", sa.String(80), primary_key=True),
        col("revision", sa.Integer, primary_key=True, autoincrement=False),
        col("kind", sa.String(12), nullable=False),
        col("unit", sa.String(30), nullable=False),
        col("category", sa.String(80), nullable=False),
        col("label", sa.String(120), nullable=False),
        check("revision > 0 AND length(trim(code)) > 0 AND length(trim(label)) > 0", name="ck_ward_definition"),
        check("(kind='number' AND length(trim(unit))>0) OR (kind='text' AND unit='-')", name="ck_ward_kind"),
        sa.UniqueConstraint("code","revision","kind","unit",name="uq_ward_definition"),
    )
    panels = sa.Table(
        "ward_panels", metadata,
        col("id", sa.Uuid, primary_key=True, default=uuid4),
        col("patient_id", sa.Uuid, sa.ForeignKey("patients.id",ondelete="RESTRICT"),nullable=False),
        col("observed_at",sa.DateTime(timezone=True),nullable=False),
        col("created_at",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        col("recorded_by",sa.String(120),nullable=False),
        col("setting",sa.String(100),nullable=False),
        col("context",sa.JSON(none_as_null=True),nullable=False,default=dict),
        col("simulation_only",sa.Boolean,nullable=False,default=True),
        check("simulation_only AND length(trim(recorded_by))>0 AND length(trim(setting))>0",name="ck_ward_simulation"),
        sa.Index("ix_ward_patient_time","patient_id","observed_at"),
    )
    readings = sa.Table(
        "ward_readings", metadata,
        col("id",sa.Uuid,primary_key=True,default=uuid4),
        col("panel_id",sa.Uuid,sa.ForeignKey("ward_panels.id",ondelete="RESTRICT"),nullable=False),
        col("code",sa.String(80),nullable=False),
        col("revision",sa.Integer,nullable=False),
        col("kind",sa.String(12),nullable=False),
        col("unit",sa.String(30),nullable=False),
        col("number_value",sa.Numeric(),nullable=True),
        col("text_value",sa.Text),
        col("missing_reason",sa.String(200)),
        col("method",sa.String(120)),
        col("body_site",sa.String(120)),
        col("device",sa.String(120)),
        col("subject_ref",sa.String(80),nullable=False,default="patient"),
        col("interval_start",sa.DateTime(timezone=True)),
        col("notes",sa.Text),
        sa.ForeignKeyConstraint(["code","revision","kind","unit"],
              ["ward_measurements."+k for k in ("code","revision","kind","unit")],ondelete="RESTRICT",name="fk_ward_definition"),
        check("length(trim(subject_ref))>0", name="ck_ward_subject"),
        check("""(missing_reason IS NOT NULL AND length(trim(missing_reason))>0
                  AND number_value IS NULL AND text_value IS NULL)
             OR (missing_reason IS NULL AND (
                 (kind='number' AND number_value IS NOT NULL AND text_value IS NULL
                  AND CAST(number_value AS TEXT) NOT IN ('NaN','Infinity','-Infinity'))
              OR (kind='text' AND number_value IS NULL AND text_value IS NOT NULL
                  AND length(trim(text_value))>0)))""",name="ck_ward_value"),
        sa.Index("ix_ward_reading_panel","panel_id","code"),
    )
    return catalog, panels, readings

class WardMeasurement(Base):
    __table__ = define(Base.metadata)[0]

class WardPanel(Base):
    __table__ = Base.metadata.tables["ward_panels"]

class WardReading(Base):
    __table__ = Base.metadata.tables["ward_readings"]
