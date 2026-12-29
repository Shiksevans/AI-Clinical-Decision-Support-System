"""Expand cardiovascular monitoring definitions."""

from alembic import op
import sqlalchemy as sa

revision = 'ca228124a001'
down_revision = 'e228903ac001'
branch_labels = None
depends_on = None

DEFINITIONS = [
    {'code': 'ecg_rhythm', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Electrocardiography', 'label': 'ECG rhythm'},
    {'code': 'ecg_ventricular_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Electrocardiography', 'label': 'ECG ventricular rate'},
    {'code': 'ecg_atrial_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Electrocardiography', 'label': 'ECG atrial rate'},
    {'code': 'ecg_pr_interval', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'PR interval'},
    {'code': 'ecg_qrs_duration', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'QRS duration'},
    {'code': 'ecg_qt_interval', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'QT interval'},
    {'code': 'ecg_qtc_bazett', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'QTc Bazett'},
    {'code': 'ecg_qtc_fridericia', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'QTc Fridericia'},
    {'code': 'ecg_rr_interval', 'revision': 1, 'kind': 'number', 'unit': 'ms', 'category': 'Electrocardiography', 'label': 'RR interval'},
    {'code': 'cardiac_index', 'revision': 1, 'kind': 'number', 'unit': 'L/min/m2', 'category': 'Haemodynamics', 'label': 'Cardiac index'},
    {'code': 'stroke_volume', 'revision': 1, 'kind': 'number', 'unit': 'mL', 'category': 'Haemodynamics', 'label': 'Stroke volume'},
    {'code': 'stroke_volume_index', 'revision': 1, 'kind': 'number', 'unit': 'mL/m2', 'category': 'Haemodynamics', 'label': 'Stroke volume index'},
    {'code': 'pulmonary_artery_systolic_pressure', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Haemodynamics', 'label': 'Pulmonary artery systolic pressure'},
    {'code': 'pulmonary_artery_diastolic_pressure', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Haemodynamics', 'label': 'Pulmonary artery diastolic pressure'},
    {'code': 'mean_pulmonary_artery_pressure', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Haemodynamics', 'label': 'Mean pulmonary artery pressure'},
    {'code': 'pulmonary_artery_wedge_pressure', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Haemodynamics', 'label': 'Pulmonary artery wedge pressure'},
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
        item["code"]
        for item in DEFINITIONS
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
            "Cannot remove cardiovascular definitions "
            "referenced by existing observations."
        )

    connection.execute(
        catalogue.delete().where(
            catalogue.c.code.in_(codes),
            catalogue.c.revision == 1,
        )
    )
