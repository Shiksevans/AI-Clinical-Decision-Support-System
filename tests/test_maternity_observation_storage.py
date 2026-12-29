
"""Synthetic maternity observation storage integrity tests."""

import unittest

from datetime import datetime, timezone
from uuid import uuid4

import sqlalchemy as sa

from app.models import MaternityPanel, MaternityReading


class MaternityObservationStorageTests(unittest.TestCase):

    def setUp(self):
        engine = sa.create_engine("sqlite://")

        self.addCleanup(engine.dispose)

        self.db = engine.connect()

        self.addCleanup(self.db.close)

        self.db.exec_driver_sql("PRAGMA foreign_keys=ON")

        md = sa.MetaData()

        self.episodes = sa.Table(
            "pregnancy_episodes",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("patient_id", sa.Uuid(), nullable=False),
            sa.UniqueConstraint("patient_id", "id"),
        )

        self.fetuses = sa.Table(
            "pregnancy_fetuses",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("pregnancy_id", sa.Uuid(), nullable=False),
            sa.UniqueConstraint("pregnancy_id", "id"),
        )

        self.catalogue = sa.Table(
            "ward_measurements",
            md,
            sa.Column("code", sa.String(80), primary_key=True),
            sa.Column("revision", sa.Integer(), primary_key=True),
            sa.Column("kind", sa.String(12), nullable=False),
            sa.Column("unit", sa.String(30), nullable=False),
            sa.UniqueConstraint(
                "code", "revision", "kind", "unit"
            ),
        )

        self.panels = MaternityPanel.__table__.to_metadata(md)
        self.readings = MaternityReading.__table__.to_metadata(md)

        md.create_all(self.db)

        self.patient = uuid4()
        self.other_patient = uuid4()

        self.episode = uuid4()
        self.other_episode = uuid4()
        self.previous_episode = uuid4()

        self.baby_a = uuid4()
        self.baby_b = uuid4()
        self.other_baby = uuid4()
        self.previous_baby = uuid4()

        self.db.execute(
            self.episodes.insert(),
            [
                {
                    "id": self.episode,
                    "patient_id": self.patient,
                },
                {
                    "id": self.other_episode,
                    "patient_id": self.other_patient,
                },
                {
                    "id": self.previous_episode,
                    "patient_id": self.patient,
                },
            ],
        )

        self.db.execute(
            self.fetuses.insert(),
            [
                {
                    "id": self.baby_a,
                    "pregnancy_id": self.episode,
                },
                {
                    "id": self.baby_b,
                    "pregnancy_id": self.episode,
                },
                {
                    "id": self.other_baby,
                    "pregnancy_id": self.other_episode,
                },
                {
                    "id": self.previous_baby,
                    "pregnancy_id": self.previous_episode,
                },
            ],
        )

        self.db.execute(
            self.catalogue.insert(),
            [
                {
                    "code": "fetal_heart_rate",
                    "revision": 1,
                    "kind": "number",
                    "unit": "/min",
                },
                {
                    "code": "maternal_pulse",
                    "revision": 1,
                    "kind": "number",
                    "unit": "/min",
                },
                {
                    "code": "fetal_movement",
                    "revision": 1,
                    "kind": "text",
                    "unit": "-",
                },
            ],
        )

    def panel(self, **changes):
        values = {
            "id": uuid4(),
            "patient_id": self.patient,
            "pregnancy_id": self.episode,
            "fetus_id": None,
            "subject_type": "maternal",
            "recorded_by": "Synthetic reviewer",
            "setting": "Maternity",
            "observed_at": datetime.now(timezone.utc),
            "simulation_only": True,
        }

        values.update(changes)

        self.db.execute(
            self.panels.insert().values(**values)
        )

        return values["id"]

    def fetal_panel(self, fetus=None):
        return self.panel(
            subject_type="fetal",
            fetus_id=fetus or self.baby_a,
        )

    def reading(self, panel_id, **changes):
        values = {
            "id": uuid4(),
            "panel_id": panel_id,
            "code": "fetal_heart_rate",
            "revision": 1,
            "kind": "number",
            "unit": "/min",
            "number_value": 140,
        }

        values.update(changes)

        self.db.execute(
            self.readings.insert().values(**values)
        )

        return values["id"]

    def reject_panel(self, **changes):
        with self.assertRaises(sa.exc.IntegrityError):
            self.panel(**changes)

    def reject_reading(self, **changes):
        panel = self.fetal_panel()

        with self.assertRaises(sa.exc.IntegrityError):
            self.reading(panel, **changes)

    def test_01_maternal_panel(self):
        self.assertIsNotNone(self.panel())

    def test_02_fetal_panel(self):
        self.assertIsNotNone(self.fetal_panel())

    def test_03_independent_twin_panels(self):
        a = self.fetal_panel(self.baby_a)
        b = self.fetal_panel(self.baby_b)
        self.assertNotEqual(a, b)

    def test_04_wrong_patient(self):
        self.reject_panel(patient_id=self.other_patient)

    def test_05_unknown_patient(self):
        self.reject_panel(patient_id=uuid4())

    def test_06_unknown_pregnancy(self):
        self.reject_panel(pregnancy_id=uuid4())

    def test_07_occasion_owned_by_another_patient(self):
        self.reject_panel(pregnancy_id=self.other_episode)

    def test_08_wrong_pregnancy_fetus(self):
        self.reject_panel(
            subject_type="fetal",
            fetus_id=self.other_baby,
        )

    def test_09_previous_pregnancy_fetus(self):
        self.reject_panel(
            subject_type="fetal",
            fetus_id=self.previous_baby,
        )

    def test_10_unknown_fetus(self):
        self.reject_panel(
            subject_type="fetal",
            fetus_id=uuid4(),
        )

    def test_11_maternal_with_fetus(self):
        self.reject_panel(fetus_id=self.baby_a)

    def test_12_fetal_without_fetus(self):
        self.reject_panel(subject_type="fetal")

    def test_13_unknown_subject(self):
        self.reject_panel(subject_type="unknown")

    def test_14_simulation_only(self):
        self.reject_panel(simulation_only=False)

    def test_15_recorder_required(self):
        self.reject_panel(recorded_by="  ")

    def test_16_setting_required(self):
        self.reject_panel(setting=" ")

    def test_17_observation_time_required(self):
        self.reject_panel(observed_at=None)

    def test_18_numeric_reading(self):
        self.assertIsNotNone(
            self.reading(self.fetal_panel())
        )

    def test_19_maternal_reading(self):
        self.assertIsNotNone(
            self.reading(
                self.panel(),
                code="maternal_pulse",
                number_value=80,
            )
        )

    def test_20_text_reading(self):
        self.assertIsNotNone(
            self.reading(
                self.fetal_panel(),
                code="fetal_movement",
                kind="text",
                unit="-",
                number_value=None,
                text_value="Documented",
            )
        )

    def test_21_missing_reason(self):
        self.assertIsNotNone(
            self.reading(
                self.fetal_panel(),
                number_value=None,
                missing_reason="Not recorded",
            )
        )

    def test_22_missing_reason_required(self):
        self.reject_reading(number_value=None)

    def test_23_blank_missing_reason(self):
        self.reject_reading(
            number_value=None,
            missing_reason=" ",
        )

    def test_24_value_and_missing_reason(self):
        self.reject_reading(
            missing_reason="Unavailable"
        )

    def test_25_text_and_number_rejected(self):
        self.reject_reading(text_value="140")

    def test_26_incorrect_unit(self):
        self.reject_reading(unit="kg")

    def test_27_incorrect_revision(self):
        self.reject_reading(revision=2)

    def test_28_unknown_measurement(self):
        self.reject_reading(code="unknown_measurement")

    def test_29_incorrect_kind(self):
        self.reject_reading(
            kind="text",
            number_value=None,
            text_value="Recorded",
        )

    def test_30_unknown_panel(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.reading(uuid4())

    def test_31_duplicate_measurement(self):
        panel = self.fetal_panel()
        self.reading(panel)

        with self.assertRaises(sa.exc.IntegrityError):
            self.reading(panel)

    def test_32_same_measurement_different_twins(self):
        a = self.fetal_panel(self.baby_a)
        b = self.fetal_panel(self.baby_b)

        self.reading(a, number_value=140)
        self.reading(b, number_value=152)

        rows = self.db.execute(
            sa.select(
                self.panels.c.fetus_id,
                self.readings.c.number_value,
            ).select_from(
                self.panels.join(
                    self.readings,
                    self.panels.c.id ==
                    self.readings.c.panel_id,
                )
            )
        ).all()

        values = dict(rows)

        self.assertEqual(values[self.baby_a], 140)
        self.assertEqual(values[self.baby_b], 152)

    def test_33_protect_panel_deletion(self):
        panel = self.fetal_panel()
        self.reading(panel)

        with self.assertRaises(sa.exc.IntegrityError):
            self.db.execute(
                self.panels.delete().where(
                    self.panels.c.id == panel
                )
            )

    def test_34_protect_fetal_deletion(self):
        self.fetal_panel()

        with self.assertRaises(sa.exc.IntegrityError):
            self.db.execute(
                self.fetuses.delete().where(
                    self.fetuses.c.id == self.baby_a
                )
            )

    def test_35_protect_pregnancy_deletion(self):
        self.panel()

        with self.assertRaises(sa.exc.IntegrityError):
            self.db.execute(
                self.episodes.delete().where(
                    self.episodes.c.id == self.episode
                )
            )

    def test_36_protect_catalogue_deletion(self):
        self.reading(self.fetal_panel())

        with self.assertRaises(sa.exc.IntegrityError):
            self.db.execute(
                self.catalogue.delete().where(
                    self.catalogue.c.code ==
                    "fetal_heart_rate"
                )
            )

    def test_37_numeric_zero_preserved(self):
        self.assertIsNotNone(
            self.reading(
                self.fetal_panel(),
                number_value=0,
            )
        )

    def test_38_empty_text_rejected(self):
        self.reject_reading(
            code="fetal_movement",
            kind="text",
            unit="-",
            number_value=None,
            text_value="  ",
        )

    def test_39_null_subject_rejected(self):
        self.reject_panel(subject_type=None)

    def test_40_null_simulation_rejected(self):
        self.reject_panel(simulation_only=None)
