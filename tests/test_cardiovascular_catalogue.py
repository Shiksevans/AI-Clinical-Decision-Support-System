
"""Cardiovascular catalogue integrity tests."""

import unittest
import sqlalchemy as sa

from datetime import datetime, timezone
from uuid import uuid4

from app.models.ward_catalog import CATALOG
from app.models.ward_observation import define


class CardiovascularCatalogueTests(unittest.TestCase):

    def setUp(self):

        self.rows = {
            (r["code"], r["revision"]): r
            for r in CATALOG
        }

    def measurement(self, code):

        return self.rows[(code, 1)]

    def test_01_codes_unique(self):

        self.assertEqual(
            len(self.rows),
            len(CATALOG),
        )

    def test_02_ecg_rhythm(self):

        row = self.measurement("ecg_rhythm")

        self.assertEqual(row["kind"], "text")
        self.assertEqual(row["unit"], "-")

    def test_03_ecg_rate_units(self):

        for code in [
            "ecg_ventricular_rate",
            "ecg_atrial_rate",
        ]:

            self.assertEqual(
                self.measurement(code)["unit"],
                "/min",
            )

    def test_04_ecg_interval_units(self):

        for code in [
            "ecg_pr_interval",
            "ecg_qrs_duration",
            "ecg_qt_interval",
            "ecg_qtc_bazett",
            "ecg_qtc_fridericia",
            "ecg_rr_interval",
        ]:

            self.assertEqual(
                self.measurement(code)["unit"],
                "ms",
            )

    def test_05_qtc_methods_distinct(self):

        self.assertNotEqual(
            self.measurement("ecg_qtc_bazett")["code"],
            self.measurement("ecg_qtc_fridericia")["code"],
        )

    def test_06_cardiac_index(self):

        self.assertEqual(
            self.measurement("cardiac_index")["unit"],
            "L/min/m2",
        )

    def test_07_stroke_volume(self):

        self.assertEqual(
            self.measurement("stroke_volume")["unit"],
            "mL",
        )

    def test_08_stroke_volume_index(self):

        self.assertEqual(
            self.measurement("stroke_volume_index")["unit"],
            "mL/m2",
        )

    def test_09_pressure_units(self):

        for code in [
            "pulmonary_artery_systolic_pressure",
            "pulmonary_artery_diastolic_pressure",
            "mean_pulmonary_artery_pressure",
            "pulmonary_artery_wedge_pressure",
        ]:

            row = self.measurement(code)

            self.assertEqual(row["unit"], "mmHg")
            self.assertEqual(row["kind"], "number")

    def test_10_original_pressure_preserved(self):

        self.assertEqual(
            self.measurement(
                "pulmonary_artery_pressure"
            )["unit"],
            "mmHg",
        )

    def test_11_ecg_category(self):

        row = self.measurement("ecg_pr_interval")

        self.assertEqual(
            row["category"],
            "Electrocardiography",
        )

    def test_12_haemodynamic_category(self):

        row = self.measurement("cardiac_index")

        self.assertEqual(
            row["category"],
            "Haemodynamics",
        )

    def test_13_existing_measurements_preserved(self):

        for code in [
            "heart_rate",
            "systolic_bp",
            "diastolic_bp",
            "cardiac_output",
            "central_venous_pressure",
            "birth_weight",
            "neonatal_weight",
            "fetal_heart_rate",
        ]:
            self.assertIn((code, 1), self.rows)

    def storage(self):

        engine = sa.create_engine("sqlite://")

        self.addCleanup(engine.dispose)

        db = engine.connect()

        self.addCleanup(db.close)

        db.exec_driver_sql(
            "PRAGMA foreign_keys=ON"
        )

        metadata = sa.MetaData()

        patients = sa.Table(
            "patients",
            metadata,
            sa.Column(
                "id",
                sa.Uuid,
                primary_key=True,
            ),
        )

        catalogue, panels, readings = define(
            metadata
        )

        metadata.create_all(db)

        db.execute(
            catalogue.insert(),
            CATALOG,
        )

        patient_id = uuid4()
        panel_id = uuid4()

        db.execute(
            patients.insert().values(id=patient_id)
        )

        db.execute(
            panels.insert().values(
                id=panel_id,
                patient_id=patient_id,
                recorded_by="Synthetic reviewer",
                setting="Critical care",
                observed_at=datetime.now(timezone.utc),
            )
        )

        return db, readings, panel_id

    def test_14_numeric_storage(self):

        db, readings, panel = self.storage()

        db.execute(
            readings.insert().values(
                panel_id=panel,
                code="ecg_pr_interval",
                revision=1,
                kind="number",
                unit="ms",
                number_value=160,
            )
        )

        value = db.scalar(
            sa.select(readings.c.number_value)
        )

        self.assertEqual(value, 160)

    def test_15_text_storage(self):

        db, readings, panel = self.storage()

        db.execute(
            readings.insert().values(
                panel_id=panel,
                code="ecg_rhythm",
                revision=1,
                kind="text",
                unit="-",
                text_value="Synthetic rhythm entry",
            )
        )

        value = db.scalar(
            sa.select(readings.c.text_value)
        )

        self.assertEqual(
            value,
            "Synthetic rhythm entry",
        )

    def test_16_incorrect_unit_rejected(self):

        db, readings, panel = self.storage()

        with self.assertRaises(sa.exc.IntegrityError):

            db.execute(
                readings.insert().values(
                    panel_id=panel,
                    code="ecg_pr_interval",
                    revision=1,
                    kind="number",
                    unit="kg",
                    number_value=160,
                )
            )

    def test_17_missing_measurement_documentation(self):

        db, readings, panel = self.storage()

        db.execute(
            readings.insert().values(
                panel_id=panel,
                code="stroke_volume",
                revision=1,
                kind="number",
                unit="mL",
                missing_reason="Equipment unavailable",
            )
        )

        reason = db.scalar(
            sa.select(readings.c.missing_reason)
        )

        self.assertEqual(
            reason,
            "Equipment unavailable",
        )

    def test_18_unknown_revision_rejected(self):

        db, readings, panel = self.storage()

        with self.assertRaises(sa.exc.IntegrityError):

            db.execute(
                readings.insert().values(
                    panel_id=panel,
                    code="cardiac_index",
                    revision=999999,
                    kind="number",
                    unit="L/min/m2",
                    number_value=3,
                )
            )
