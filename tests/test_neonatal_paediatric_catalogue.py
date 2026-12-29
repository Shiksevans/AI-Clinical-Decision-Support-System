"""Neonatal and paediatric catalogue integrity."""

import unittest
from collections import Counter
from app.models.ward_catalog import CATALOG

EXPECTED = [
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


class NeonatalPaediatricCatalogueTests(unittest.TestCase):

    def setUp(self):

        self.rows = {
            (r["code"], r["revision"]): r
            for r in CATALOG
        }

        self.new = {
            r["code"]: r
            for r in EXPECTED
        }

    def measurement(self, code):

        return self.rows[(code, 1)]

    def test_01_complete_expansion(self):

        self.assertEqual(len(EXPECTED), 36)

        for row in EXPECTED:

            with self.subTest(code=row["code"]):

                self.assertEqual(
                    self.measurement(row["code"]),
                    row,
                )

    def test_02_unique_codes(self):

        self.assertEqual(len(self.new), 36)

    def test_03_unique_revision_keys(self):

        self.assertEqual(
            len(self.rows),
            len(CATALOG),
        )

    def test_04_categories(self):

        counts = Counter(
            row["category"]
            for row in EXPECTED
        )

        self.assertEqual(len(counts), 6)

        for count in counts.values():
            self.assertEqual(count, 6)

    def test_05_temperature_units(self):

        for code in [
            "incubator_air_temperature",
            "incubator_set_temperature",
            "servo_temperature_setting",
        ]:

            self.assertEqual(
                self.measurement(code)["unit"],
                "Cel",
            )

    def test_06_humidity(self):

        self.assertEqual(
            self.measurement(
                "incubator_humidity"
            )["unit"],
            "%",
        )

    def test_07_bilirubin_units(self):

        for code in [
            "total_serum_bilirubin",
            "transcutaneous_bilirubin",
            "conjugated_bilirubin",
            "unconjugated_bilirubin",
        ]:

            self.assertEqual(
                self.measurement(code)["unit"],
                "umol/L",
            )

    def test_08_distinct_bilirubin_methods(self):

        self.assertNotEqual(
            self.measurement(
                "total_serum_bilirubin"
            )["code"],
            self.measurement(
                "transcutaneous_bilirubin"
            )["code"],
        )

    def test_09_event_duration(self):

        self.assertEqual(
            self.measurement(
                "apnoea_event_duration"
            )["unit"],
            "s",
        )

    def test_10_event_heart_rate(self):

        self.assertEqual(
            self.measurement(
                "event_lowest_heart_rate"
            )["unit"],
            "/min",
        )

    def test_11_event_oxygen_saturation(self):

        self.assertEqual(
            self.measurement(
                "event_lowest_spo2"
            )["unit"],
            "%",
        )

    def test_12_feeding_duration(self):

        self.assertEqual(
            self.measurement(
                "breastfeeding_duration"
            )["unit"],
            "min",
        )

    def test_13_feeding_tube_length(self):

        self.assertEqual(
            self.measurement(
                "feeding_tube_external_length"
            )["unit"],
            "cm",
        )

    def test_14_nappy_count(self):

        row = self.measurement("wet_nappy_count")

        self.assertEqual(row["kind"], "number")
        self.assertEqual(row["unit"], "1")

    def test_15_developmental_observations(self):

        for row in EXPECTED:

            if row["category"] == "Child development and function":

                self.assertEqual(row["kind"], "text")
                self.assertEqual(row["unit"], "-")

    def test_16_existing_growth_preserved(self):

        for code in [
            "birth_weight",
            "neonatal_weight",
            "head_circumference",
            "recumbent_length",
            "weight",
            "height",
        ]:

            self.assertIn((code, 1), self.rows)

    def test_17_existing_apgar_preserved(self):

        for code in [
            "apgar_appearance",
            "apgar_pulse",
            "apgar_grimace",
            "apgar_activity",
            "apgar_respiration",
        ]:

            self.assertIn((code, 1), self.rows)

    def test_18_fluid_definitions_preserved(self):

        for code in [
            "oral_intake",
            "enteral_intake",
            "iv_intake",
            "urine_output",
        ]:

            self.assertEqual(
                self.measurement(code)["unit"],
                "mL",
            )

    def test_19_prior_expansions_preserved(self):

        for code in [
            "cardiac_index",
            "ecg_pr_interval",
            "arterial_ph",
            "hfov_frequency",
            "cpap_set_pressure",
        ]:

            self.assertIn((code, 1), self.rows)

    def test_20_no_duplicate_fluid_volumes(self):

        for row in EXPECTED:

            self.assertNotEqual(
                row["unit"],
                "mL",
            )
