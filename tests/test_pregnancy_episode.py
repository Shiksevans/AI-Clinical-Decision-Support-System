
"""Pregnancy episode database integrity tests."""

import unittest

from datetime import date
from uuid import uuid4

import sqlalchemy as sa

from app.models import PregnancyEpisode


class PregnancyEpisodeTests(unittest.TestCase):

    def setUp(self):

        engine = sa.create_engine("sqlite://")

        self.addCleanup(engine.dispose)

        self.db = engine.connect()

        self.addCleanup(self.db.close)

        self.db.exec_driver_sql(
            "PRAGMA foreign_keys=ON"
        )

        md = sa.MetaData()

        self.patients = sa.Table(
            "patients",
            md,
            sa.Column(
                "id",
                sa.Uuid(),
                primary_key=True,
            ),
        )

        self.table = PregnancyEpisode.__table__.to_metadata(
            md
        )

        md.create_all(self.db)

        self.pid = uuid4()

        self.db.execute(
            self.patients.insert().values(
                id=self.pid
            )
        )

    def save(self, **changes):

        row = {
            "patient_id": self.pid,
            "status": "active",
            "recorded_by": "Synthetic reviewer",
            "simulation_only": True,
        }

        row.update(changes)

        return self.db.execute(
            self.table.insert().values(**row)
        )

    def reject(self, **changes):

        with self.assertRaises(sa.exc.IntegrityError):
            self.save(**changes)

    def test_01_create_episode(self):

        self.save()

        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(self.table)
            ),
            1,
        )

    def test_02_unique_identifier(self):

        first = self.save(
            status="closed"
        ).inserted_primary_key[0]

        second = self.save().inserted_primary_key[0]

        self.assertNotEqual(first, second)

    def test_03_unknown_patient(self):

        self.reject(patient_id=uuid4())

    def test_04_invalid_status(self):

        self.reject(status="invalid")

    def test_05_simulation_only(self):

        self.reject(simulation_only=False)

    def test_06_empty_recorder(self):

        self.reject(recorded_by="")

    def test_07_whitespace_recorder(self):

        self.reject(recorded_by="     ")

    def test_08_negative_gravidity(self):

        self.reject(gravidity=-1)

    def test_09_zero_gravidity(self):

        self.reject(gravidity=0)

    def test_10_negative_parity(self):

        self.reject(parity=-1)

    def test_11_zero_parity_allowed(self):

        self.save(parity=0)

    def test_12_zero_fetal_count(self):

        self.reject(fetal_count=0)

    def test_13_negative_fetal_count(self):

        self.reject(fetal_count=-1)

    def test_14_singleton(self):

        self.save(fetal_count=1)

    def test_15_twins(self):

        self.save(fetal_count=2)

    def test_16_triplets(self):

        self.save(fetal_count=3)

    def test_17_unknown_fetal_count(self):

        self.save(fetal_count=None)

    def test_18_unknown_dating(self):

        self.save(
            last_menstrual_period=None,
            estimated_due_date=None,
        )

    def test_19_reference_date_only(self):

        self.reject(
            dating_reference_date=date(
                2026, 5, 1
            )
        )

    def test_20_reference_age_only(self):

        self.reject(
            gestational_age_days_at_reference=140
        )

    def test_21_negative_reference_age(self):

        self.reject(
            dating_reference_date=date(
                2026, 5, 1
            ),
            gestational_age_days_at_reference=-1,
        )

    def test_22_valid_reference(self):

        self.save(
            dating_reference_date=date(
                2026, 5, 1
            ),
            gestational_age_days_at_reference=140,
        )

    def test_23_active_with_end_date(self):

        self.reject(
            pregnancy_end_date=date(
                2026, 12, 1
            )
        )

    def test_24_completed_without_end_date(self):

        self.reject(status="completed")

    def test_25_completed_pregnancy(self):

        self.save(
            status="completed",
            pregnancy_end_date=date(
                2026, 10, 15
            ),
        )

    def test_26_end_before_lmp(self):

        self.reject(
            status="completed",
            last_menstrual_period=date(
                2026, 6, 1
            ),
            pregnancy_end_date=date(
                2026, 5, 1
            ),
        )

    def test_27_due_date_before_lmp(self):

        self.reject(
            last_menstrual_period=date(
                2026, 6, 1
            ),
            estimated_due_date=date(
                2026, 5, 1
            ),
        )

    def test_28_duplicate_active_pregnancy(self):

        self.save()
        self.reject()

    def test_29_multiple_previous_pregnancies(self):

        self.save(
            status="completed",
            pregnancy_end_date=date(
                2020, 3, 1
            ),
        )

        self.save(
            status="completed",
            pregnancy_end_date=date(
                2023, 5, 1
            ),
        )

        self.save()

        total = self.db.scalar(
            sa.select(sa.func.count())
            .select_from(self.table)
        )

        self.assertEqual(total, 3)

    def test_30_independent_patient_pregnancies(self):

        self.save()

        other = uuid4()

        self.db.execute(
            self.patients.insert().values(
                id=other
            )
        )

        self.save(patient_id=other)

    def test_31_patient_deletion_protection(self):

        self.save()

        with self.assertRaises(sa.exc.IntegrityError):

            self.db.execute(
                self.patients.delete()
                .where(self.patients.c.id == self.pid)
            )

    def test_32_entered_in_error(self):

        self.save(status="entered_in_error")

        self.save()

    def test_33_new_active_after_closure(self):

        self.save()

        self.db.execute(
            self.table.update()
            .where(self.table.c.patient_id == self.pid)
            .values(status="closed")
        )

        self.save()

    def test_34_creation_timestamps(self):

        self.save()

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertIsNotNone(row["created_at"])
        self.assertIsNotNone(row["updated_at"])

    def test_35_empty_dating_method(self):

        self.reject(dating_method="   ")

    def test_36_empty_facility(self):

        self.reject(care_facility="   ")

    def test_37_unknown_obstetric_history(self):

        self.save(
            gravidity=None,
            parity=None,
        )

    def test_38_duplicate_episode_id(self):

        oid = uuid4()

        self.save(
            id=oid,
            status="closed",
        )

        self.reject(id=oid)

    def test_39_documented_obstetric_history(self):

        self.save(
            gravidity=3,
            parity=2,
            fetal_count=2,
            dating_method="Synthetic dating record",
            care_facility="Demo maternity hospital",
            notes="Synthetic pregnancy episode",
        )

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertEqual(row["gravidity"], 3)
        self.assertEqual(row["parity"], 2)
        self.assertEqual(row["fetal_count"], 2)

    def test_40_zero_reference_age(self):

        self.save(
            dating_reference_date=date(
                2026, 1, 1
            ),
            gestational_age_days_at_reference=0,
        )
