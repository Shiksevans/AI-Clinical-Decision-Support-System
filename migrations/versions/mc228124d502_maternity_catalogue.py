"""Publish 40 dedicated maternity measurements."""

from alembic import op
import sqlalchemy as sa

revision = "mc228124d502"
down_revision = "mf228124d501"
branch_labels = None
depends_on = None

DEFINITIONS = [{'code': 'fhr_baseline',
  'revision': 1,
  'kind': 'number',
  'unit': '/min',
  'category': 'Fetal heart monitoring',
  'label': 'Baseline fetal heart rate'},
 {'code': 'fhr_baseline_variability',
  'revision': 1,
  'kind': 'number',
  'unit': '/min',
  'category': 'Fetal heart monitoring',
  'label': 'Baseline fetal heart rate variability'},
 {'code': 'fhr_accelerations',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate accelerations'},
 {'code': 'fhr_decelerations',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate decelerations'},
 {'code': 'fhr_deceleration_type',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate deceleration type'},
 {'code': 'fhr_deceleration_duration',
  'revision': 1,
  'kind': 'number',
  'unit': 's',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate deceleration duration'},
 {'code': 'fhr_monitoring_method',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate monitoring method'},
 {'code': 'fhr_trace_quality',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate trace quality'},
 {'code': 'fhr_monitoring_duration',
  'revision': 1,
  'kind': 'number',
  'unit': 'min',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate monitoring duration'},
 {'code': 'fhr_signal_loss',
  'revision': 1,
  'kind': 'number',
  'unit': '%',
  'category': 'Fetal heart monitoring',
  'label': 'Fetal heart rate signal loss'},
 {'code': 'fetal_biparietal_diameter',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal biparietal diameter'},
 {'code': 'fetal_head_circumference',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal ultrasound head circumference'},
 {'code': 'fetal_abdominal_circumference',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal ultrasound abdominal circumference'},
 {'code': 'fetal_femur_length',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal femur length'},
 {'code': 'estimated_fetal_weight',
  'revision': 1,
  'kind': 'number',
  'unit': 'g',
  'category': 'Fetal ultrasound and growth',
  'label': 'Estimated fetal weight'},
 {'code': 'fetal_crown_rump_length',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal crown-rump length'},
 {'code': 'fetal_occipitofrontal_diameter',
  'revision': 1,
  'kind': 'number',
  'unit': 'mm',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal occipitofrontal diameter'},
 {'code': 'fetal_ultrasound_findings',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal ultrasound and growth',
  'label': 'Fetal ultrasound examination notes'},
 {'code': 'fetal_lie',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Fetal lie'},
 {'code': 'fetal_position',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Fetal position'},
 {'code': 'fetal_station',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Fetal station'},
 {'code': 'fetal_head_descent',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Fetal head descent'},
 {'code': 'fetal_caput',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Caput'},
 {'code': 'fetal_moulding',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Fetal examination',
  'label': 'Fetal skull moulding'},
 {'code': 'fetal_movement_count',
  'revision': 1,
  'kind': 'number',
  'unit': '1',
  'category': 'Fetal examination',
  'label': 'Fetal movement count'},
 {'code': 'fetal_movement_observation_duration',
  'revision': 1,
  'kind': 'number',
  'unit': 'min',
  'category': 'Fetal examination',
  'label': 'Fetal movement observation duration'},
 {'code': 'cervical_effacement',
  'revision': 1,
  'kind': 'number',
  'unit': '%',
  'category': 'Maternal and obstetric examination',
  'label': 'Cervical effacement'},
 {'code': 'cervical_position',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Cervical position'},
 {'code': 'cervical_consistency',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Cervical consistency'},
 {'code': 'uterine_resting_tone',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Uterine resting tone during labour'},
 {'code': 'uterine_tenderness',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Uterine tenderness'},
 {'code': 'maternal_abdominal_examination',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Maternal abdominal examination'},
 {'code': 'maternal_headache',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Maternal headache documentation'},
 {'code': 'maternal_visual_symptoms',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Maternal visual symptoms'},
 {'code': 'maternal_epigastric_pain',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Maternal epigastric pain'},
 {'code': 'maternal_fluid_leakage',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Maternal and obstetric examination',
  'label': 'Maternal fluid leakage'},
 {'code': 'amniotic_fluid_appearance',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Amniotic fluid and placenta',
  'label': 'Amniotic fluid appearance'},
 {'code': 'amniotic_fluid_odour',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Amniotic fluid and placenta',
  'label': 'Amniotic fluid odour'},
 {'code': 'placental_location',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Amniotic fluid and placenta',
  'label': 'Placental location'},
 {'code': 'placental_examination_findings',
  'revision': 1,
  'kind': 'text',
  'unit': '-',
  'category': 'Amniotic fluid and placenta',
  'label': 'Placental examination findings'}]


def catalogue_table():
    return sa.table(
        "ward_measurements",
        sa.column("code", sa.String(80)),
        sa.column("revision", sa.Integer()),
        sa.column("kind", sa.String(12)),
        sa.column("unit", sa.String(30)),
        sa.column("category", sa.String(80)),
        sa.column("label", sa.String(120)),
    )


def upgrade():
    connection = op.get_bind()

    catalogue = catalogue_table()

    codes = [row["code"] for row in DEFINITIONS]

    if len(codes) != 40 or len(set(codes)) != 40:
        raise RuntimeError(
            "Invalid maternity catalogue migration."
        )

    existing = connection.scalar(
        sa.select(sa.func.count())
        .select_from(catalogue)
        .where(catalogue.c.code.in_(codes))
    )

    if existing:
        raise RuntimeError(
            "Maternity measurement code already exists."
        )

    if not all(
        code.replace("_", "").isalnum()
        and code.isascii()
        for code in codes
    ):
        raise RuntimeError("Invalid measurement code.")

    literals = ", ".join(
        "'" + code + "'" for code in codes
    )

    op.execute(
        """
        CREATE FUNCTION wardlight_ward_maternity_guard()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $guard$
        BEGIN
            IF NEW.code IN ("""
        + literals
        + """) THEN
                RAISE EXCEPTION
                    'Dedicated maternity measurement cannot be stored in ward readings'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_ward_dedicated_maternity';
            END IF;

            RETURN NEW;
        END;
        $guard$;
        """
    )

    op.execute("""
        CREATE TRIGGER trg_ward_dedicated_maternity
        BEFORE INSERT OR UPDATE OF code ON ward_readings
        FOR EACH ROW
        EXECUTE FUNCTION wardlight_ward_maternity_guard()
    """)

    op.bulk_insert(
        catalogue,
        DEFINITIONS,
    )


def downgrade():
    connection = op.get_bind()

    connection.execute(sa.text(
        "LOCK TABLE ward_measurements, ward_readings, "
        "maternity_readings IN ACCESS EXCLUSIVE MODE"
    ))

    catalogue = catalogue_table()

    codes = [row["code"] for row in DEFINITIONS]

    for table_name in [
        "ward_readings",
        "maternity_readings",
    ]:
        readings = sa.table(
            table_name,
            sa.column("code", sa.String(80)),
            sa.column("revision", sa.Integer()),
        )

        used = connection.scalar(
            sa.select(sa.func.count())
            .select_from(readings)
            .where(
                readings.c.code.in_(codes),
                readings.c.revision == 1,
            )
        )

        if used:
            raise RuntimeError(
                "Cannot remove referenced maternity measurements."
            )

    existing = connection.execute(
        sa.select(catalogue)
        .where(catalogue.c.code.in_(codes))
    ).mappings().all()

    expected = {
        row["code"]: row
        for row in DEFINITIONS
    }

    if (
        len(existing) != len(expected)
        or any(
            dict(row) != expected.get(row["code"])
            for row in existing
        )
    ):
        raise RuntimeError(
            "Maternity catalogue has changed. Downgrade refused."
        )

    deleted = connection.execute(
        catalogue.delete().where(
            catalogue.c.code.in_(codes),
            catalogue.c.revision == 1,
        )
    )

    if deleted.rowcount != 40:
        raise RuntimeError(
            "Unexpected maternity catalogue deletion count."
        )

    op.execute(
        "DROP TRIGGER trg_ward_dedicated_maternity "
        "ON ward_readings"
    )

    op.execute(
        "DROP FUNCTION wardlight_ward_maternity_guard()"
    )
