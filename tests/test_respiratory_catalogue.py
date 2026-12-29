"""Respiratory measurement catalogue tests."""

import unittest

from app.models.ward_catalog import CATALOG

EXPECTED = [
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


class RespiratoryCatalogueTests(unittest.TestCase):

    def setUp(self):

        self.catalogue = {
            (row["code"], row["revision"]): row
            for row in CATALOG
        }

        self.expected = {
            row["code"]: row
            for row in EXPECTED
        }

    def test_01_all_new_definitions(self):

        self.assertEqual(len(EXPECTED), 48)

        for row in EXPECTED:

            with self.subTest(code=row["code"]):

                self.assertEqual(
                    self.catalogue[(row["code"], 1)],
                    row,
                )

    def test_02_unique_revision_keys(self):

        self.assertEqual(
            len(self.catalogue),
            len(CATALOG),
        )

    def test_03_new_codes_unique(self):

        self.assertEqual(len(self.expected), 48)

    def test_04_ecg_preserved(self):

        self.assertEqual(
            self.catalogue[
                ("ecg_pr_interval", 1)
            ]["unit"],
            "ms",
        )

    def test_05_original_respiratory_preserved(self):

        for code in [
            "respiratory_rate",
            "oxygen_saturation",
            "peep",
            "tidal_volume",
            "fio2",
            "end_tidal_co2",
            "plateau_pressure",
        ]:

            self.assertIn(
                (code, 1),
                self.catalogue,
            )

    def test_06_ventilation_category(self):

        self.assertEqual(
            sum(
                row["category"] == "Mechanical ventilation"
                for row in EXPECTED
            ),
            12,
        )

    def test_07_niv_category(self):

        self.assertEqual(
            sum(
                row["category"]
                == "Non-invasive respiratory support"
                for row in EXPECTED
            ),
            10,
        )

    def test_08_airway_category(self):

        self.assertEqual(
            sum(
                row["category"]
                == "Airway and tracheostomy"
                for row in EXPECTED
            ),
            12,
        )

    def test_09_blood_gas_category(self):

        self.assertEqual(
            sum(
                row["category"] == "Blood gases"
                for row in EXPECTED
            ),
            8,
        )

    def test_10_hfov_category(self):

        self.assertEqual(
            sum(
                row["category"]
                == "High-frequency ventilation"
                for row in EXPECTED
            ),
            6,
        )

    def test_11_pressure_units(self):

        for code in [
            "set_peep",
            "intrinsic_peep",
            "mean_airway_pressure",
            "driving_pressure",
            "niv_ipap",
            "niv_epap",
            "ett_cuff_pressure",
        ]:

            self.assertEqual(
                self.expected[code]["unit"],
                "cm[H2O]",
            )

    def test_12_fio2_units(self):

        for code in [
            "ventilator_set_fio2",
            "ventilator_measured_fio2",
            "high_flow_set_fio2",
            "hfov_set_fio2",
        ]:

            self.assertEqual(
                self.expected[code]["unit"],
                "%",
            )

    def test_13_ph_units(self):

        for code in ["arterial_ph", "venous_ph"]:

            self.assertEqual(
                self.expected[code]["unit"],
                "1",
            )

    def test_14_blood_gas_pressure_units(self):

        for code in [
            "arterial_pao2",
            "arterial_paco2",
            "venous_pco2",
        ]:

            self.assertEqual(
                self.expected[code]["unit"],
                "mmHg",
            )

    def test_15_airway_dimensions(self):

        self.assertEqual(
            self.expected[
                "ett_internal_diameter"
            ]["unit"],
            "mm",
        )

        self.assertEqual(
            self.expected[
                "ett_insertion_depth"
            ]["unit"],
            "cm",
        )

    def test_16_hfov_frequency(self):

        self.assertEqual(
            self.expected["hfov_frequency"]["unit"],
            "Hz",
        )

    def test_17_distinct_set_and_measured_values(self):

        for first, second in [
            ("set_peep", "measured_total_peep"),
            ("cpap_set_pressure", "cpap_measured_pressure"),
            ("ventilator_set_fio2", "ventilator_measured_fio2"),
        ]:

            self.assertIn(first, self.expected)
            self.assertIn(second, self.expected)

            self.assertNotEqual(
                self.expected[first]["code"],
                self.expected[second]["code"],
            )

    def test_18_text_fields(self):

        for row in EXPECTED:

            if row["kind"] == "text":

                self.assertEqual(row["unit"], "-")

    def test_19_numeric_fields(self):

        for row in EXPECTED:

            if row["kind"] == "number":

                self.assertNotEqual(row["unit"], "-")

    def test_20_catalogue_exceeds_first_200(self):

        self.assertGreater(len(CATALOG), 200)
