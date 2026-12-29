"""Expand respiratory and ventilation documentation."""

from alembic import op
import sqlalchemy as sa

revision = 'rb228124b001'
down_revision = 'ca228124a001'
branch_labels = None
depends_on = None

DEFINITIONS = [
    {'code': 'set_ventilator_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Mechanical ventilation', 'label': 'Set ventilator respiratory rate'},
    {'code': 'measured_total_respiratory_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Mechanical ventilation', 'label': 'Measured total respiratory rate'},
    {'code': 'spontaneous_respiratory_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Mechanical ventilation', 'label': 'Spontaneous respiratory rate'},
    {'code': 'ventilator_set_fio2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Mechanical ventilation', 'label': 'Ventilator set FiO2'},
    {'code': 'ventilator_measured_fio2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Mechanical ventilation', 'label': 'Ventilator measured FiO2'},
    {'code': 'set_peep', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Mechanical ventilation', 'label': 'Set PEEP'},
    {'code': 'measured_total_peep', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Mechanical ventilation', 'label': 'Measured total PEEP'},
    {'code': 'intrinsic_peep', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Mechanical ventilation', 'label': 'Intrinsic PEEP'},
    {'code': 'mean_airway_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Mechanical ventilation', 'label': 'Mean airway pressure'},
    {'code': 'driving_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Mechanical ventilation', 'label': 'Driving pressure'},
    {'code': 'exhaled_tidal_volume', 'revision': 1, 'kind': 'number', 'unit': 'mL', 'category': 'Mechanical ventilation', 'label': 'Exhaled tidal volume'},
    {'code': 'inspiratory_time', 'revision': 1, 'kind': 'number', 'unit': 's', 'category': 'Mechanical ventilation', 'label': 'Inspiratory time'},
    {'code': 'cpap_set_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Non-invasive respiratory support', 'label': 'CPAP set pressure'},
    {'code': 'cpap_measured_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Non-invasive respiratory support', 'label': 'CPAP measured pressure'},
    {'code': 'niv_ipap', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Non-invasive respiratory support', 'label': 'NIV inspiratory positive airway pressure'},
    {'code': 'niv_epap', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Non-invasive respiratory support', 'label': 'NIV expiratory positive airway pressure'},
    {'code': 'niv_backup_rate', 'revision': 1, 'kind': 'number', 'unit': '/min', 'category': 'Non-invasive respiratory support', 'label': 'NIV backup rate'},
    {'code': 'niv_interface', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Non-invasive respiratory support', 'label': 'NIV interface'},
    {'code': 'niv_mask_leak', 'revision': 1, 'kind': 'number', 'unit': 'L/min', 'category': 'Non-invasive respiratory support', 'label': 'NIV mask leak'},
    {'code': 'high_flow_set_flow', 'revision': 1, 'kind': 'number', 'unit': 'L/min', 'category': 'Non-invasive respiratory support', 'label': 'High-flow set gas flow'},
    {'code': 'high_flow_set_fio2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Non-invasive respiratory support', 'label': 'High-flow set FiO2'},
    {'code': 'respiratory_support_tolerance', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Non-invasive respiratory support', 'label': 'Respiratory support tolerance'},
    {'code': 'ett_internal_diameter', 'revision': 1, 'kind': 'number', 'unit': 'mm', 'category': 'Airway and tracheostomy', 'label': 'Endotracheal tube internal diameter'},
    {'code': 'ett_insertion_depth', 'revision': 1, 'kind': 'number', 'unit': 'cm', 'category': 'Airway and tracheostomy', 'label': 'Endotracheal tube insertion depth'},
    {'code': 'ett_depth_landmark', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Tube depth reference landmark'},
    {'code': 'ett_cuff_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Airway and tracheostomy', 'label': 'Endotracheal cuff pressure'},
    {'code': 'airway_securement', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Airway securement'},
    {'code': 'tracheostomy_internal_diameter', 'revision': 1, 'kind': 'number', 'unit': 'mm', 'category': 'Airway and tracheostomy', 'label': 'Tracheostomy tube internal diameter'},
    {'code': 'tracheostomy_tube_type', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Tracheostomy tube type'},
    {'code': 'tracheostomy_cuff_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'Airway and tracheostomy', 'label': 'Tracheostomy cuff pressure'},
    {'code': 'tracheostomy_stoma_condition', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Tracheostomy stoma condition'},
    {'code': 'airway_secretion_colour', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Airway secretion colour'},
    {'code': 'airway_secretion_consistency', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Airway secretion consistency'},
    {'code': 'airway_secretion_amount', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'Airway and tracheostomy', 'label': 'Airway secretion amount'},
    {'code': 'arterial_ph', 'revision': 1, 'kind': 'number', 'unit': '1', 'category': 'Blood gases', 'label': 'Arterial pH'},
    {'code': 'arterial_pao2', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Blood gases', 'label': 'Arterial oxygen partial pressure'},
    {'code': 'arterial_paco2', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Blood gases', 'label': 'Arterial carbon dioxide partial pressure'},
    {'code': 'arterial_bicarbonate', 'revision': 1, 'kind': 'number', 'unit': 'mmol/L', 'category': 'Blood gases', 'label': 'Arterial bicarbonate'},
    {'code': 'arterial_base_excess', 'revision': 1, 'kind': 'number', 'unit': 'mmol/L', 'category': 'Blood gases', 'label': 'Arterial base excess'},
    {'code': 'arterial_sao2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'Blood gases', 'label': 'Arterial oxygen saturation'},
    {'code': 'venous_ph', 'revision': 1, 'kind': 'number', 'unit': '1', 'category': 'Blood gases', 'label': 'Venous pH'},
    {'code': 'venous_pco2', 'revision': 1, 'kind': 'number', 'unit': 'mmHg', 'category': 'Blood gases', 'label': 'Venous carbon dioxide partial pressure'},
    {'code': 'hfov_frequency', 'revision': 1, 'kind': 'number', 'unit': 'Hz', 'category': 'High-frequency ventilation', 'label': 'HFOV frequency'},
    {'code': 'hfov_amplitude', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'High-frequency ventilation', 'label': 'HFOV pressure amplitude'},
    {'code': 'hfov_mean_airway_pressure', 'revision': 1, 'kind': 'number', 'unit': 'cm[H2O]', 'category': 'High-frequency ventilation', 'label': 'HFOV mean airway pressure'},
    {'code': 'hfov_set_fio2', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'High-frequency ventilation', 'label': 'HFOV set FiO2'},
    {'code': 'hfov_inspiratory_time_percent', 'revision': 1, 'kind': 'number', 'unit': '%', 'category': 'High-frequency ventilation', 'label': 'HFOV inspiratory time percentage'},
    {'code': 'hfov_chest_oscillation', 'revision': 1, 'kind': 'text', 'unit': '-', 'category': 'High-frequency ventilation', 'label': 'HFOV chest oscillation observation'},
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
            "Respiratory definitions are referenced "
            "by existing observations."
        )

    connection.execute(
        catalogue.delete().where(
            catalogue.c.code.in_(codes),
            catalogue.c.revision == 1,
        )
    )
