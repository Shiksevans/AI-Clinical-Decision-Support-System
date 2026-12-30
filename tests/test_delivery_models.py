"""Isolated relational integrity tests for delivery models."""

import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.models.fetus import PregnancyFetus
from app.models.delivery import (
    BirthOutcome,
    DeliveryEpisode,
    NewbornLink,
)


class DeliveryModelTests(unittest.TestCase):

    def setUp(self):

        self.engine = sa.create_engine("sqlite+pysqlite:///:memory:")

        @sa.event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")

        self.metadata = sa.MetaData()

        self.patients = sa.Table(
            "patients",
            self.metadata,
            sa.Column("id", sa.Uuid(), primary_key=True),
        )

        self.pregnancies = sa.Table(
            "pregnancy_episodes",
            self.metadata,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column(
                "patient_id",
                sa.Uuid(),
                sa.ForeignKey("patients.id"),
                nullable=False,
            ),
            sa.UniqueConstraint("patient_id", "id"),
        )

        self.fetuses = sa.Table(
            "pregnancy_fetuses",
            self.metadata,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column(
                "pregnancy_id",
                sa.Uuid(),
                sa.ForeignKey("pregnancy_episodes.id"),
                nullable=False,
            ),
            sa.UniqueConstraint("pregnancy_id", "id"),
        )

        self.deliveries = DeliveryEpisode.__table__.to_metadata(
            self.metadata
        )

        self.outcomes = BirthOutcome.__table__.to_metadata(
            self.metadata
        )

        self.links = NewbornLink.__table__.to_metadata(
            self.metadata
        )

        self.metadata.create_all(self.engine)

        self.db = self.engine.connect()

        self.mother = uuid4()
        self.other_mother = uuid4()
        self.baby_a = uuid4()
        self.baby_b = uuid4()

        self.pregnancy = uuid4()
        self.other_pregnancy = uuid4()

        self.fetus_a = uuid4()
        self.fetus_b = uuid4()
        self.other_fetus = uuid4()

        self.delivery = uuid4()
        self.outcome_a = uuid4()
        self.outcome_b = uuid4()

        for patient in [
            self.mother,
            self.other_mother,
            self.baby_a,
            self.baby_b,
        ]:
            self.db.execute(
                self.patients.insert().values(id=patient)
            )

        for episode, patient in [
            (self.pregnancy, self.mother),
            (self.other_pregnancy, self.other_mother),
        ]:
            self.db.execute(
                self.pregnancies.insert().values(
                    id=episode,
                    patient_id=patient,
                )
            )

        for fetus, pregnancy in [
            (self.fetus_a, self.pregnancy),
            (self.fetus_b, self.pregnancy),
            (self.other_fetus, self.other_pregnancy),
        ]:
            self.db.execute(
                self.fetuses.insert().values(
                    id=fetus,
                    pregnancy_id=pregnancy,
                )
            )

        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_delivery(self, **changes):

        values = {
            "id": self.delivery,
            "patient_id": self.mother,
            "pregnancy_id": self.pregnancy,
            "recorded_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.deliveries.insert().values(**values)
        )

    def add_outcome(self, **changes):

        values = {
            "id": self.outcome_a,
            "patient_id": self.mother,
            "pregnancy_id": self.pregnancy,
            "delivery_id": self.delivery,
            "fetus_id": self.fetus_a,
            "birth_order": 1,
            "recorded_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.outcomes.insert().values(**values)
        )

    def add_link(self, **changes):

        values = {
            "maternal_patient_id": self.mother,
            "birth_outcome_id": self.outcome_a,
            "newborn_patient_id": self.baby_a,
            "linked_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.links.insert().values(**values)
        )

    def prepare_outcome(self):
        self.add_delivery()
        self.add_outcome()

    def prepare_twins(self):

        self.add_delivery()
        self.add_outcome()

        self.add_outcome(
            id=self.outcome_b,
            fetus_id=self.fetus_b,
            birth_order=2,
        )

    def count(self, table):
        return self.db.scalar(
            sa.select(sa.func.count()).select_from(table)
        )

    def test_01_existing_metadata(self):
        self.assertEqual(Patient.__tablename__, "patients")
        self.assertEqual(
            PregnancyEpisode.__table__.name,
            "pregnancy_episodes",
        )
        self.assertEqual(
            PregnancyFetus.__table__.name,
            "pregnancy_fetuses",
        )

    def test_02_postgresql_ddl_compilation(self):

        for model in [
            DeliveryEpisode,
            BirthOutcome,
            NewbornLink,
        ]:
            sql = str(
                CreateTable(model.__table__).compile(
                    dialect=postgresql.dialect()
                )
            )

            self.assertIn("CREATE TABLE", sql)
            self.assertIn("FOREIGN KEY", sql)

    def test_03_valid_delivery(self):
        self.add_delivery()
        self.assertEqual(self.count(self.deliveries), 1)

    def test_04_delivery_defaults(self):
        self.add_delivery()

        row = self.db.execute(
            sa.select(self.deliveries)
        ).mappings().one()

        self.assertEqual(row["status"], "draft")
        self.assertTrue(row["simulation_only"])
        self.assertIsNotNone(row["created_at"])
        self.assertIsNotNone(row["updated_at"])

    def test_05_wrong_mother(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(
                patient_id=self.other_mother
            )

    def test_06_unknown_pregnancy(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(
                pregnancy_id=uuid4()
            )

    def test_07_duplicate_delivery(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_delivery(id=uuid4())

    def test_08_invalid_delivery_status(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(status="invalid")

    def test_09_non_simulation_delivery(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(simulation_only=False)

    def test_10_blank_recorder(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(recorded_by="   ")

    def test_11_blank_facility(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(facility="   ")

    def test_12_missing_completion_time(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(status="completed")

    def test_13_missing_start_time(self):
        with self.assertRaises(IntegrityError):
            self.add_delivery(status="in_progress")

    def test_14_reversed_delivery_time(self):

        now = datetime.now(timezone.utc)

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                status="completed",
                started_at=now,
                completed_at=now - timedelta(hours=1),
            )

    def test_15_valid_completed_delivery(self):

        now = datetime.now(timezone.utc)

        self.add_delivery(
            status="completed",
            started_at=now - timedelta(hours=1),
            completed_at=now,
        )

        self.assertEqual(self.count(self.deliveries), 1)

    def test_16_valid_outcome(self):
        self.prepare_outcome()
        self.assertEqual(self.count(self.outcomes), 1)

    def test_17_wrong_fetus(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(fetus_id=self.other_fetus)

    def test_18_wrong_delivery(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(delivery_id=uuid4())

    def test_19_wrong_outcome_mother(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(patient_id=self.other_mother)

    def test_20_zero_birth_order(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(birth_order=0)

    def test_21_negative_birth_order(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(birth_order=-1)

    def test_22_duplicate_fetal_outcome(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_outcome(id=uuid4(), birth_order=2)

    def test_23_duplicate_birth_order(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_outcome(
                id=self.outcome_b,
                fetus_id=self.fetus_b,
                birth_order=1,
            )

    def test_24_independent_twins(self):
        self.prepare_twins()
        self.assertEqual(self.count(self.outcomes), 2)

    def test_25_reverse_twin_birth_order(self):

        self.add_delivery()

        self.add_outcome(
            id=self.outcome_b,
            fetus_id=self.fetus_b,
            birth_order=1,
        )

        self.add_outcome(
            id=self.outcome_a,
            fetus_id=self.fetus_a,
            birth_order=2,
        )

        rows = self.db.execute(
            sa.select(self.outcomes).order_by(
                self.outcomes.c.birth_order
            )
        ).mappings().all()

        self.assertEqual(rows[0]["fetus_id"], self.fetus_b)
        self.assertEqual(rows[1]["fetus_id"], self.fetus_a)

    def test_26_non_simulation_outcome(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(simulation_only=False)

    def test_27_invalid_birth_weight(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(birth_weight_g=-100)

    def test_28_zero_birth_weight(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(birth_weight_g=0)

    def test_29_blank_outcome_code(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(outcome_code="   ")

    def test_30_blank_delivery_method(self):
        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(delivery_method_code="   ")

    def test_31_valid_newborn_link(self):
        self.prepare_outcome()
        self.add_link()
        self.assertEqual(self.count(self.links), 1)

    def test_32_maternal_self_link_rejected(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(newborn_patient_id=self.mother)

    def test_33_wrong_link_mother(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(
                maternal_patient_id=self.other_mother
            )

    def test_34_nonexistent_newborn(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(newborn_patient_id=uuid4())

    def test_35_duplicate_outcome_link(self):
        self.prepare_outcome()
        self.add_link()

        with self.assertRaises(IntegrityError):
            self.add_link(newborn_patient_id=self.baby_b)

    def test_36_duplicate_newborn_link(self):
        self.prepare_twins()
        self.add_link()

        with self.assertRaises(IntegrityError):
            self.add_link(
                birth_outcome_id=self.outcome_b,
                newborn_patient_id=self.baby_a,
            )

    def test_37_non_simulation_link(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(simulation_only=False)

    def test_38_independent_twin_links(self):

        self.prepare_twins()

        self.add_link()

        self.add_link(
            birth_outcome_id=self.outcome_b,
            newborn_patient_id=self.baby_b,
        )

        self.assertEqual(self.count(self.links), 2)

    def test_39_blank_link_recorder(self):
        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(linked_by="   ")

    def test_40_transaction_rollback(self):

        self.prepare_twins()
        self.add_link()

        self.db.rollback()

        self.assertEqual(self.count(self.deliveries), 0)
        self.assertEqual(self.count(self.outcomes), 0)
        self.assertEqual(self.count(self.links), 0)

    def test_41_delivery_request_uniqueness(self):

        key = uuid4()

        self.add_delivery(
            status="entered_in_error",
            idempotency_key=key,
            entered_in_error_at=datetime.now(timezone.utc),
            entered_in_error_by="Synthetic reviewer",
            entered_in_error_reason="Synthetic correction",
        )

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                id=uuid4(),
                idempotency_key=key,
            )

    def test_42_outcome_request_uniqueness(self):

        key = uuid4()

        self.add_delivery()

        self.add_outcome(
            idempotency_key=key,
        )

        with self.assertRaises(IntegrityError):
            self.add_outcome(
                id=self.outcome_b,
                fetus_id=self.fetus_b,
                birth_order=2,
                idempotency_key=key,
            )

    def test_43_link_request_uniqueness(self):

        key = uuid4()

        self.prepare_twins()

        self.add_link(
            idempotency_key=key,
        )

        with self.assertRaises(IntegrityError):
            self.add_link(
                birth_outcome_id=self.outcome_b,
                newborn_patient_id=self.baby_b,
                idempotency_key=key,
            )

    def test_44_restrict_delivery_deletion(self):

        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.db.execute(self.deliveries.delete())

    def test_45_restrict_outcome_deletion(self):

        self.prepare_outcome()
        self.add_link()

        with self.assertRaises(IntegrityError):
            self.db.execute(self.outcomes.delete())



    def correction_values(self):

        return {
            "entered_in_error_at": datetime.now(timezone.utc),
            "entered_in_error_by": "Synthetic reviewer",
            "entered_in_error_reason": "Synthetic record correction",
        }

    def test_46_delivery_error_requires_metadata(self):

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                status="entered_in_error"
            )

    def test_47_delivery_valid_correction(self):

        self.add_delivery(
            status="entered_in_error",
            **self.correction_values(),
        )

        self.assertEqual(self.count(self.deliveries), 1)

    def test_48_delivery_blank_reason(self):

        values = self.correction_values()
        values["entered_in_error_reason"] = "   "

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                status="entered_in_error",
                **values,
            )

    def test_49_delivery_blank_reviewer(self):

        values = self.correction_values()
        values["entered_in_error_by"] = "   "

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                status="entered_in_error",
                **values,
            )

    def test_50_delivery_missing_correction_time(self):

        values = self.correction_values()
        values["entered_in_error_at"] = None

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                status="entered_in_error",
                **values,
            )

    def test_51_active_delivery_rejects_error_metadata(self):

        with self.assertRaises(IntegrityError):
            self.add_delivery(
                **self.correction_values()
            )

    def test_52_delivery_replacement(self):

        self.add_delivery(
            status="entered_in_error",
            **self.correction_values(),
        )

        self.add_delivery(id=uuid4())

        self.assertEqual(self.count(self.deliveries), 2)

    def test_53_outcome_default_current(self):

        self.prepare_outcome()

        status = self.db.scalar(
            sa.select(self.outcomes.c.record_status)
        )

        self.assertEqual(status, "current")

    def test_54_invalid_outcome_record_status(self):

        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(
                record_status="invalid"
            )

    def test_55_outcome_error_requires_metadata(self):

        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(
                record_status="entered_in_error"
            )

    def test_56_current_outcome_rejects_error_metadata(self):

        self.add_delivery()

        with self.assertRaises(IntegrityError):
            self.add_outcome(
                **self.correction_values()
            )

    def test_57_corrected_fetal_outcome_replacement(self):

        self.prepare_outcome()

        self.db.execute(
            self.outcomes.update()
            .where(self.outcomes.c.id == self.outcome_a)
            .values(
                record_status="entered_in_error",
                **self.correction_values(),
            )
        )

        self.add_outcome(id=uuid4())

        self.assertEqual(self.count(self.outcomes), 2)

        current = self.db.scalar(
            sa.select(sa.func.count())
            .select_from(self.outcomes)
            .where(self.outcomes.c.record_status == "current")
        )

        self.assertEqual(current, 1)

    def test_58_corrected_outcome_preserves_history(self):

        self.prepare_outcome()

        self.db.execute(
            self.outcomes.update()
            .where(self.outcomes.c.id == self.outcome_a)
            .values(
                record_status="entered_in_error",
                **self.correction_values(),
            )
        )

        row = self.db.execute(
            sa.select(self.outcomes)
        ).mappings().one()

        self.assertEqual(row["id"], self.outcome_a)
        self.assertEqual(row["fetus_id"], self.fetus_a)
        self.assertEqual(row["birth_order"], 1)

        self.assertEqual(
            row["record_status"],
            "entered_in_error",
        )

        self.assertEqual(
            row["entered_in_error_by"],
            "Synthetic reviewer",
        )

    def test_59_link_default_current(self):

        self.prepare_outcome()
        self.add_link()

        status = self.db.scalar(
            sa.select(self.links.c.record_status)
        )

        self.assertEqual(status, "current")

    def test_60_invalid_link_record_status(self):

        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(
                record_status="invalid"
            )

    def test_61_link_error_requires_metadata(self):

        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(
                record_status="entered_in_error"
            )

    def test_62_current_link_rejects_error_metadata(self):

        self.prepare_outcome()

        with self.assertRaises(IntegrityError):
            self.add_link(
                **self.correction_values()
            )

    def test_63_corrected_newborn_link_replacement(self):

        self.prepare_outcome()
        self.add_link()

        self.db.execute(
            self.links.update().values(
                record_status="entered_in_error",
                **self.correction_values(),
            )
        )

        self.add_link(
            newborn_patient_id=self.baby_b,
        )

        self.assertEqual(self.count(self.links), 2)

        current = self.db.execute(
            sa.select(self.links)
            .where(self.links.c.record_status == "current")
        ).mappings().one()

        self.assertEqual(
            current["newborn_patient_id"],
            self.baby_b,
        )

    def test_64_corrected_link_preserves_original(self):

        self.prepare_outcome()
        self.add_link()

        self.db.execute(
            self.links.update().values(
                record_status="entered_in_error",
                **self.correction_values(),
            )
        )

        original = self.db.execute(
            sa.select(self.links)
        ).mappings().one()

        self.assertEqual(
            original["newborn_patient_id"],
            self.baby_a,
        )

        self.assertEqual(
            original["birth_outcome_id"],
            self.outcome_a,
        )

        self.assertEqual(
            original["record_status"],
            "entered_in_error",
        )

        self.assertIsNotNone(
            original["entered_in_error_at"]
        )

    def test_65_correction_transaction_rollback(self):

        self.prepare_outcome()
        self.add_link()

        self.db.commit()

        self.db.execute(
            self.links.update().values(
                record_status="entered_in_error",
                **self.correction_values(),
            )
        )

        self.add_link(
            newborn_patient_id=self.baby_b,
        )

        self.db.rollback()

        rows = self.db.execute(
            sa.select(self.links)
        ).mappings().all()

        self.assertEqual(len(rows), 1)

        self.assertEqual(
            rows[0]["record_status"],
            "current",
        )

        self.assertEqual(
            rows[0]["newborn_patient_id"],
            self.baby_a,
        )


if __name__ == "__main__":
    unittest.main()