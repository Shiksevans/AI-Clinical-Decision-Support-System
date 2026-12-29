
"""Database integrity tests for persistent fetal identities."""

import unittest

from datetime import date
from uuid import uuid4

import sqlalchemy as sa

from app.models import PregnancyFetus


class PregnancyFetusTests(unittest.TestCase):

    def setUp(self):

        engine = sa.create_engine("sqlite://")

        self.addCleanup(engine.dispose)

        self.db = engine.connect()

        self.addCleanup(self.db.close)

        self.db.exec_driver_sql(
            "PRAGMA foreign_keys=ON"
        )

        md = sa.MetaData()

        self.pregnancies = sa.Table(
            "pregnancy_episodes",
            md,
            sa.Column(
                "id",
                sa.Uuid(),
                primary_key=True,
            ),
        )

        self.table = PregnancyFetus.__table__.to_metadata(
            md
        )

        md.create_all(self.db)

        self.first = uuid4()
        self.second = uuid4()

        self.db.execute(
            self.pregnancies.insert(),
            [
                {"id": self.first},
                {"id": self.second},
            ],
        )

    def save(self, **changes):

        values = {
            "pregnancy_id": self.first,
            "fetus_number": 1,
            "identifier_label": "Baby A",
            "status": "active",
            "recorded_by": "Synthetic reviewer",
            "simulation_only": True,
        }

        values.update(changes)

        return self.db.execute(
            self.table.insert().values(**values)
        )

    def reject(self, **changes):

        with self.assertRaises(sa.exc.IntegrityError):

            self.save(**changes)

    def count(self):

        return self.db.scalar(
            sa.select(sa.func.count())
            .select_from(self.table)
        )

    def test_01_singleton(self):

        self.save()

        self.assertEqual(self.count(), 1)

    def test_02_twins(self):

        self.save()

        self.save(
            fetus_number=2,
            identifier_label="Baby B",
        )

        self.assertEqual(self.count(), 2)

    def test_03_triplets(self):

        for number in range(1, 4):

            self.save(
                fetus_number=number,
                identifier_label=f"Fetus {number}",
            )

        self.assertEqual(self.count(), 3)

    def test_04_higher_order_pregnancy(self):

        for number in range(1, 6):

            self.save(
                fetus_number=number,
                identifier_label=f"Fetus {number}",
            )

        self.assertEqual(self.count(), 5)

    def test_05_independent_identifiers(self):

        first = self.save().inserted_primary_key[0]

        second = self.save(
            fetus_number=2,
            identifier_label="Baby B",
        ).inserted_primary_key[0]

        self.assertNotEqual(first, second)

    def test_06_unknown_pregnancy(self):

        self.reject(pregnancy_id=uuid4())

    def test_07_zero_number(self):

        self.reject(fetus_number=0)

    def test_08_negative_number(self):

        self.reject(fetus_number=-1)

    def test_09_null_number(self):

        self.reject(fetus_number=None)

    def test_10_empty_label(self):

        self.reject(identifier_label="")

    def test_11_blank_label(self):

        self.reject(identifier_label="   ")

    def test_12_null_label(self):

        self.reject(identifier_label=None)

    def test_13_duplicate_number(self):

        self.save()

        self.reject(
            identifier_label="Baby B"
        )

    def test_14_duplicate_label(self):

        self.save()

        self.reject(fetus_number=2)

    def test_15_case_insensitive_label(self):

        self.save()

        self.reject(
            fetus_number=2,
            identifier_label="baby a",
        )

    def test_16_trimmed_label(self):

        self.save()

        self.reject(
            fetus_number=2,
            identifier_label="  Baby A  ",
        )

    def test_17_same_label_different_pregnancy(self):

        self.save()

        self.save(
            pregnancy_id=self.second
        )

        self.assertEqual(self.count(), 2)

    def test_18_same_number_different_pregnancy(self):

        self.save()

        self.save(
            pregnancy_id=self.second,
            identifier_label="Different label",
        )

        self.assertEqual(self.count(), 2)

    def test_19_invalid_status(self):

        self.reject(status="unknown")

    def test_20_delivered_status(self):

        self.save(status="delivered")

    def test_21_ended_status(self):

        self.save(status="ended")

    def test_22_entered_in_error(self):

        self.save(status="entered_in_error")

    def test_23_blank_recorder(self):

        self.reject(recorded_by="   ")

    def test_24_empty_recorder(self):

        self.reject(recorded_by="")

    def test_25_missing_recorder(self):

        self.reject(recorded_by=None)

    def test_26_simulation_only(self):

        self.reject(simulation_only=False)

    def test_27_missing_pregnancy(self):

        self.reject(pregnancy_id=None)

    def test_28_duplicate_uuid(self):

        oid = uuid4()

        self.save(id=oid)

        self.reject(
            id=oid,
            fetus_number=2,
            identifier_label="Baby B",
        )

    def test_29_pregnancy_delete_protection(self):

        self.save()

        with self.assertRaises(sa.exc.IntegrityError):

            self.db.execute(
                self.pregnancies.delete()
                .where(
                    self.pregnancies.c.id == self.first
                )
            )

    def test_30_optional_identification_date(self):

        self.save(identified_on=None)

    def test_31_identification_date(self):

        self.save(
            identified_on=date(2026, 9, 15)
        )

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertEqual(
            row["identified_on"],
            date(2026, 9, 15),
        )

    def test_32_identification_notes(self):

        self.save(
            identification_notes="Synthetic position record"
        )

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertEqual(
            row["identification_notes"],
            "Synthetic position record",
        )

    def test_33_creation_timestamps(self):

        self.save()

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertIsNotNone(row["created_at"])
        self.assertIsNotNone(row["updated_at"])

    def test_34_status_update_preserves_identity(self):

        oid = self.save().inserted_primary_key[0]

        self.db.execute(
            self.table.update()
            .where(self.table.c.id == oid)
            .values(status="delivered")
        )

        row = self.db.execute(
            sa.select(self.table)
        ).mappings().one()

        self.assertEqual(row["id"], oid)
        self.assertEqual(row["status"], "delivered")
        self.assertEqual(row["pregnancy_id"], self.first)

    def test_35_independent_twin_statuses(self):

        first = self.save().inserted_primary_key[0]

        second = self.save(
            fetus_number=2,
            identifier_label="Baby B",
        ).inserted_primary_key[0]

        self.db.execute(
            self.table.update()
            .where(self.table.c.id == first)
            .values(status="delivered")
        )

        other = self.db.execute(
            sa.select(self.table)
            .where(self.table.c.id == second)
        ).mappings().one()

        self.assertEqual(other["status"], "active")

    def test_36_pregnancy_history_separation(self):

        self.save()
        self.save(pregnancy_id=self.second)

        total = self.db.scalar(
            sa.select(sa.func.count())
            .select_from(self.table)
            .where(
                self.table.c.pregnancy_id == self.first
            )
        )

        self.assertEqual(total, 1)
