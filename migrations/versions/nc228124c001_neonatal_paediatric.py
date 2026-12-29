"""Expand neonatal and paediatric observations."""

from alembic import op
import sqlalchemy as sa

revision = 'nc228124c001'
down_revision = 'rb228124b001'
branch_labels = None
depends_on = None

DEFINITIONS = [
    {'code': 'incubator_air_temperature', 'revision': 1, 'kind': 'number', 'unit': 'Cel', 'category': 'Neonatal thermal care', 'label': 'Incubator air temperature'},
    {'code': 'incubator_set_temperature', 'revision': 1, 'kind': 'number', 'unit': 'Cel', 'category': 'Neonatal thermal care', 'label': 'Incubator set temperature'},
    {'code': 'incubator_humidity', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Neonatal thermal care', 'label': 'Incubator humidity'},
    {'code': 'servo_temperature_setting', 'revision': 1, 'kind': 'number', 'unit': 'Cel', 'category': 'Neonatal thermal care', 'label': 'Servo-controlled temperature setting'},
    {'code': 'temperature_probe_site', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal thermal care', 'label': 'Temperature probe site'},
    {'code': 'thermal_support_device', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal thermal care', 'label': 'Thermal support device'},
    {'code': 'total_serum_bilirubin', 'revision': 1, 'kind': 'number', 'unit': 'umol/L', 'category': 'Neonatal jaundice', 'label': 'Total serum bilirubin'},
    {'code': 'transcutaneous_bilirubin', 'revision': 1, 'kind': 'number', 'unit': 'umol/L', 'category': 'Neonatal jaundice', 'label': 'Transcutaneous bilirubin'},
    {'code': 'conjugated_bilirubin', 'revision': 1, 'kind': 'number', 'unit': 'umol/L', 'category': 'Neonatal jaundice', 'label': 'Conjugated bilirubin'},
    {'code': 'unconjugated_bilirubin', 'revision': 1, 'kind': 'number', 'unit': 'umol/L', 'category': 'Neonatal jaundice', 'label': 'Unconjugated bilirubin'},
    {'code': 'phototherapy_status', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal jaundice', 'label': 'Phototherapy status'},
    {'code': 'phototherapy_device', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal jaundice', 'label': 'Phototherapy device'},
    {'code': 'apnoea_event_duration', 'revision': 1, 'kind': 'number', 'unit': 's', 'category': 'Neonatal respiratory events', 'label': 'Apnoea event duration'},
    {'code': 'event_lowest_heart_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Neonatal respiratory events', 'label': 'Lowest heart rate during event'},
    {'code': 'event_lowest_spo2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Neonatal respiratory events', 'label': 'Lowest oxygen saturation during event'},
    {'code': 'respiratory_event_description', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal respiratory events', 'label': 'Respiratory event description'},
    {'code': 'respiratory_event_intervention', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal respiratory events', 'label': 'Respiratory event intervention documented'},
    {'code': 'respiratory_event_recovery', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Neonatal respiratory events', 'label': 'Respiratory event recovery observation'},
    {'code': 'breastfeeding_duration', 'revision': 1, 'kind': 'number', 'unit': 'min', 'category': 'Infant feeding and tubes', 'label': 'Breastfeeding duration'},
    {'code': 'breast_attachment_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Infant feeding and tubes', 'label': 'Breast attachment observation'},
    {'code': 'suck_swallow_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Infant feeding and tubes', 'label': 'Sucking and swallowing observation'},
    {'code': 'milk_feed_type', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Infant feeding and tubes', 'label': 'Milk or feed type'},
    {'code': 'feeding_tube_type', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Infant feeding and tubes', 'label': 'Feeding tube type'},
    {'code': 'feeding_tube_external_length', 'revision': 1, 'kind': 'number', 'unit': 'cm', 'category': 'Infant feeding and tubes', 'label': 'External feeding tube length'},
    {'code': 'oral_mucosa_appearance', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Paediatric hydration', 'label': 'Oral mucous membrane appearance'},
    {'code': 'hydration_eye_appearance', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Paediatric hydration', 'label': 'Eye appearance for hydration'},
    {'code': 'skin_turgor', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Paediatric hydration', 'label': 'Skin turgor'},
    {'code': 'tear_production', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Paediatric hydration', 'label': 'Tear production'},
    {'code': 'wet_nappy_count', 'revision': 1, 'kind': 'number', 'unit': '1', 'category': 'Paediatric hydration', 'label': 'Wet nappy count'},
    {'code': 'caregiver_hydration_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Paediatric hydration', 'label': 'Caregiver hydration observation'},
    {'code': 'gross_motor_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Gross motor observation'},
    {'code': 'fine_motor_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Fine motor observation'},
    {'code': 'developmental_communication', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Developmental communication observation'},
    {'code': 'social_emotional_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Social and emotional observation'},
    {'code': 'cognitive_play_observation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Cognitive and play observation'},
    {'code': 'caregiver_developmental_concerns', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Child development and function', 'label': 'Caregiver developmental concerns'},
]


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

    op.bulk_insert(
        catalogue_table(),
        DEFINITIONS,
    )


def downgrade():

    connection = op.get_bind()

    catalogue = catalogue_table()

    readings = sa.table(
        "ward_readings",
        sa.column("code", sa.String(80)),
        sa.column("revision", sa.Integer()),
    )

    codes = [
        row["code"]
        for row in DEFINITIONS
    ]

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
            "Cannot remove definitions referenced "
            "by existing observations."
        )

    connection.execute(
        catalogue.delete().where(
            catalogue.c.code.in_(codes),
            catalogue.c.revision == 1,
        )
    )
