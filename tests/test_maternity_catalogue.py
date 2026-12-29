
"""Maternity catalogue and subject classification tests."""

import re
import unittest

from collections import Counter

from app.models.ward_catalog import CATALOG

from app.models.maternity_catalog import (
    MATERNITY_DEFINITIONS,
    MATERNITY_CODES,
    EXISTING_FETAL_CODES,
    EXISTING_MATERNAL_CODES,
    NEW_FETAL_CODES,
    NEW_MATERNAL_CODES,
    FETAL_CODES,
    MATERNAL_CODES,
    PREGNANCY_CONTEXT_CODES,
    SUBJECT_BY_CODE,
    measurement_subject,
    subject_allowed,
)


class MaternityCatalogueTests(unittest.TestCase):

    def setUp(self):
        self.rows = MATERNITY_DEFINITIONS

        self.lookup = {
            row["code"]: row for row in self.rows
        }

        self.existing = {
            row["code"]: row for row in CATALOG
        }

    def test_01_definition_count(self):
        self.assertEqual(len(self.rows), 40)

    def test_02_unique_codes(self):
        self.assertEqual(len(self.lookup), 40)

    def test_03_unique_labels(self):
        labels = {
            row["label"].strip().casefold()
            for row in self.rows
        }
        self.assertEqual(len(labels), 40)

    def test_04_no_incompatible_existing_codes(self):
        for row in self.rows:
            old = self.existing.get(row["code"])
            if old:
                self.assertEqual(old, row)

    def test_05_valid_code_format(self):
        for row in self.rows:
            self.assertRegex(
                row["code"],
                re.compile(r"^[a-z][a-z0-9_]*$"),
            )

    def test_06_code_length(self):
        for row in self.rows:
            self.assertLessEqual(len(row["code"]), 80)

    def test_07_label_length(self):
        for row in self.rows:
            self.assertTrue(row["label"].strip())
            self.assertLessEqual(len(row["label"]), 120)

    def test_08_category_length(self):
        for row in self.rows:
            self.assertTrue(row["category"].strip())
            self.assertLessEqual(len(row["category"]), 80)

    def test_09_revision_one(self):
        for row in self.rows:
            self.assertEqual(row["revision"], 1)

    def test_10_valid_kinds(self):
        for row in self.rows:
            self.assertIn(row["kind"], {"number", "text"})

    def test_11_text_units(self):
        for row in self.rows:
            if row["kind"] == "text":
                self.assertEqual(row["unit"], "-")

    def test_12_numeric_units(self):
        for row in self.rows:
            if row["kind"] == "number":
                self.assertIn(
                    row["unit"],
                    {"/min", "s", "min", "%", "mm", "g", "1"},
                )

    def test_13_category_counts(self):
        counts = Counter(
            row["category"] for row in self.rows
        )

        self.assertEqual(
            dict(counts),
            {
                "Fetal heart monitoring": 10,
                "Fetal ultrasound and growth": 8,
                "Fetal examination": 8,
                "Maternal and obstetric examination": 10,
                "Amniotic fluid and placenta": 4,
            },
        )

    def test_14_existing_fetal_codes(self):
        self.assertEqual(len(EXISTING_FETAL_CODES), 3)

        for code in EXISTING_FETAL_CODES:
            self.assertIn(code, self.existing)

    def test_15_existing_maternal_codes(self):
        self.assertEqual(len(EXISTING_MATERNAL_CODES), 11)

        for code in EXISTING_MATERNAL_CODES:
            self.assertIn(code, self.existing)

    def test_16_new_fetal_codes(self):
        self.assertEqual(len(NEW_FETAL_CODES), 26)

    def test_17_new_maternal_codes(self):
        self.assertEqual(len(NEW_MATERNAL_CODES), 10)

    def test_18_context_codes(self):
        self.assertEqual(len(PREGNANCY_CONTEXT_CODES), 4)

    def test_19_total_maternity_codes(self):
        self.assertEqual(len(MATERNITY_CODES), 54)

    def test_20_no_subject_overlap(self):
        self.assertTrue(
            FETAL_CODES.isdisjoint(MATERNAL_CODES)
        )

        self.assertTrue(
            FETAL_CODES.isdisjoint(PREGNANCY_CONTEXT_CODES)
        )

        self.assertTrue(
            MATERNAL_CODES.isdisjoint(PREGNANCY_CONTEXT_CODES)
        )

    def test_21_complete_classification(self):
        self.assertEqual(
            set(SUBJECT_BY_CODE),
            set(MATERNITY_CODES),
        )

    def test_22_fetal_heart_rate_subject(self):
        self.assertEqual(
            measurement_subject("fetal_heart_rate"),
            "fetal",
        )

    def test_23_maternal_pulse_subject(self):
        self.assertEqual(
            measurement_subject("maternal_pulse"),
            "maternal",
        )

    def test_24_fetal_measurement_on_mother_rejected(self):
        for code in FETAL_CODES:
            self.assertFalse(
                subject_allowed(code, "maternal")
            )

    def test_25_maternal_measurement_on_fetus_rejected(self):
        for code in MATERNAL_CODES:
            self.assertFalse(
                subject_allowed(code, "fetal")
            )

    def test_26_correct_fetal_subject(self):
        for code in FETAL_CODES:
            self.assertTrue(
                subject_allowed(code, "fetal")
            )

    def test_27_correct_maternal_subject(self):
        for code in MATERNAL_CODES:
            self.assertTrue(
                subject_allowed(code, "maternal")
            )

    def test_28_unresolved_context_blocked(self):
        for code in PREGNANCY_CONTEXT_CODES:
            self.assertFalse(
                subject_allowed(code, "maternal")
            )
            self.assertFalse(
                subject_allowed(code, "fetal")
            )

    def test_29_unknown_code_rejected(self):
        with self.assertRaises(ValueError):
            measurement_subject("unknown_measurement")

    def test_30_unknown_subject_rejected(self):
        self.assertFalse(
            subject_allowed("fetal_heart_rate", "unknown")
        )

    def test_31_generic_patient_subject_rejected(self):
        self.assertFalse(
            subject_allowed("fetal_heart_rate", "patient")
        )

    def test_32_invalid_code_type(self):
        self.assertFalse(subject_allowed(None, "fetal"))

        with self.assertRaises(ValueError):
            measurement_subject(None)

    def test_33_immutable_subject_map(self):
        with self.assertRaises(TypeError):
            SUBJECT_BY_CODE["fetal_heart_rate"] = "maternal"

    def test_34_fetal_baseline_unit(self):
        self.assertEqual(
            self.lookup["fhr_baseline"]["unit"],
            "/min",
        )

    def test_35_fetal_variability_unit(self):
        self.assertEqual(
            self.lookup["fhr_baseline_variability"]["unit"],
            "/min",
        )

    def test_36_fetal_weight_unit(self):
        self.assertEqual(
            self.lookup["estimated_fetal_weight"]["unit"],
            "g",
        )

    def test_37_fetal_biometry_units(self):
        for code in [
            "fetal_biparietal_diameter",
            "fetal_head_circumference",
            "fetal_abdominal_circumference",
            "fetal_femur_length",
            "fetal_crown_rump_length",
            "fetal_occipitofrontal_diameter",
        ]:
            self.assertEqual(
                self.lookup[code]["unit"], "mm"
            )

    def test_38_movement_count_unit(self):
        self.assertEqual(
            self.lookup["fetal_movement_count"]["unit"],
            "1",
        )

    def test_39_percentage_units(self):
        for code in [
            "fhr_signal_loss",
            "cervical_effacement",
        ]:
            self.assertEqual(
                self.lookup[code]["unit"], "%"
            )

    def test_40_expected_definition_fields(self):
        expected = {
            "code",
            "revision",
            "kind",
            "unit",
            "category",
            "label",
        }

        for row in self.rows:
            self.assertEqual(set(row), expected)
