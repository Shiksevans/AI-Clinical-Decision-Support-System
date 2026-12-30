"""Rollback-only PostgreSQL delivery guard integration tests."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4
import unittest

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql

from app.database import engine

from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.models.fetus import PregnancyFetus

from app.models.delivery import (
    DeliveryEpisode,
    BirthOutcome,
    NewbornLink,
)

from app.models.delivery_guards import (
    GUARDED_TABLES,
    guard_statements,
    guard_removal_statements,
)


class DeliveryGuardTests(unittest.TestCase):

    def setUp(self):

        self.db = engine.connect()
        self.addCleanup(self.db.close)

        self.transaction = self.db.begin()
        self.addCleanup(self.rollback_transaction)

        self.db.exec_driver_sql(
            "SET LOCAL lock_timeout = '5s'"
        )

        self.db.exec_driver_sql(
            "SET LOCAL statement_timeout = '30s'"
        )

        self.assertEqual(
            self.db.dialect.name,
            "postgresql",
        )

        self.delivery = DeliveryEpisode.__table__
        self.outcome = BirthOutcome.__table__
        self.link = NewbornLink.__table__

        dialect = postgresql.dialect()

        for table in [
            self.delivery,
            self.outcome,
            self.link,
        ]:

            ddl = str(
                CreateTable(
                    table,
                    include_foreign_key_constraints=[],
                ).compile(dialect=dialect)
            )

            ddl = ddl.replace(
                "CREATE TABLE ",
                "CREATE TEMPORARY TABLE ",
                1,
            )

            self.db.exec_driver_sql(
                ddl + " ON COMMIT DROP"
            )

            for index in table.indexes:

                index_sql = str(
                    CreateIndex(index).compile(
                        dialect=dialect
                    )
                )

                self.db.exec_driver_sql(index_sql)

            for statement in guard_statements(
                table.name,
                "pg_temp",
            ):
                self.db.exec_driver_sql(statement)

        self.mother = uuid4()
        self.pregnancy = uuid4()
        self.fetus = uuid4()
        self.newborn = uuid4()

        self.delivery_id = uuid4()
        self.outcome_id = uuid4()
        self.link_id = uuid4()

        self.now = datetime.now(timezone.utc)

        self.db.execute(
            self.delivery.insert().values(
                id=self.delivery_id,
                patient_id=self.mother,
                pregnancy_id=self.pregnancy,
                recorded_by="Synthetic recorder",
                idempotency_key=uuid4(),
            )
        )

        self.db.execute(
            self.outcome.insert().values(
                id=self.outcome_id,
                patient_id=self.mother,
                pregnancy_id=self.pregnancy,
                delivery_id=self.delivery_id,
                fetus_id=self.fetus,
                birth_order=1,
                recorded_by="Synthetic recorder",
                idempotency_key=uuid4(),
            )
        )

        self.db.execute(
            self.link.insert().values(
                id=self.link_id,
                maternal_patient_id=self.mother,
                birth_outcome_id=self.outcome_id,
                newborn_patient_id=self.newborn,
                linked_by="Synthetic recorder",
                idempotency_key=uuid4(),
            )
        )

    def rollback_transaction(self):

        if self.transaction.is_active:
            self.transaction.rollback()

    def reject(self, statement, expected_message):

        with self.assertRaises(IntegrityError) as caught:

            with self.db.begin_nested():
                self.db.execute(statement)

        original = caught.exception.orig

        self.assertEqual(
            getattr(
                original,
                "sqlstate",
                getattr(original, "pgcode", None),
            ),
            "23514",
        )

        self.assertIn(
            expected_message,
            str(original),
        )

    def correction(self):

        return {
            "entered_in_error_at": self.now,
            "entered_in_error_by": "Synthetic reviewer",
            "entered_in_error_reason": "Synthetic correction",
        }

    def invalidate(self, table):

        column = (
            "status"
            if table.name == "delivery_episodes"
            else "record_status"
        )

        self.db.execute(
            table.update().values(
                **{
                    column: "entered_in_error",
                    **self.correction(),
                }
            )
        )

    def start_delivery(self):

        self.db.execute(
            self.delivery.update().values(
                status="in_progress",
                started_at=self.now - timedelta(hours=1),
            )
        )

    def complete_delivery(self):

        self.start_delivery()

        self.db.execute(
            self.delivery.update().values(
                status="completed",
                completed_at=self.now,
            )
        )

    def identity_rejected(self, table, **values):

        self.reject(
            table.update().values(**values),
            "identity cannot be reassigned",
        )

    def test_01_delivery_uuid_locked(self):
        self.identity_rejected(
            self.delivery,
            id=uuid4(),
        )

    def test_02_maternal_identity_locked(self):
        self.identity_rejected(
            self.delivery,
            patient_id=uuid4(),
        )

    def test_03_pregnancy_identity_locked(self):
        self.identity_rejected(
            self.delivery,
            pregnancy_id=uuid4(),
        )

    def test_04_delivery_request_locked(self):
        self.identity_rejected(
            self.delivery,
            idempotency_key=uuid4(),
        )

    def test_05_delivery_recorder_locked(self):
        self.identity_rejected(
            self.delivery,
            recorded_by="Different recorder",
        )

    def test_06_delivery_creation_locked(self):
        self.identity_rejected(
            self.delivery,
            created_at=self.now - timedelta(days=1),
        )

    def test_07_delivery_simulation_locked(self):
        self.identity_rejected(
            self.delivery,
            simulation_only=False,
        )

    def test_08_outcome_uuid_locked(self):
        self.identity_rejected(
            self.outcome,
            id=uuid4(),
        )

    def test_09_outcome_mother_locked(self):
        self.identity_rejected(
            self.outcome,
            patient_id=uuid4(),
        )

    def test_10_outcome_pregnancy_locked(self):
        self.identity_rejected(
            self.outcome,
            pregnancy_id=uuid4(),
        )

    def test_11_outcome_delivery_locked(self):
        self.identity_rejected(
            self.outcome,
            delivery_id=uuid4(),
        )

    def test_12_outcome_fetus_locked(self):
        self.identity_rejected(
            self.outcome,
            fetus_id=uuid4(),
        )

    def test_13_outcome_birth_order_locked(self):
        self.identity_rejected(
            self.outcome,
            birth_order=2,
        )

    def test_14_outcome_request_locked(self):
        self.identity_rejected(
            self.outcome,
            idempotency_key=uuid4(),
        )

    def test_15_outcome_recorder_locked(self):
        self.identity_rejected(
            self.outcome,
            recorded_by="Changed recorder",
        )

    def test_16_link_uuid_locked(self):
        self.identity_rejected(
            self.link,
            id=uuid4(),
        )

    def test_17_link_mother_locked(self):
        self.identity_rejected(
            self.link,
            maternal_patient_id=uuid4(),
        )

    def test_18_link_outcome_locked(self):
        self.identity_rejected(
            self.link,
            birth_outcome_id=uuid4(),
        )

    def test_19_link_newborn_locked(self):
        self.identity_rejected(
            self.link,
            newborn_patient_id=uuid4(),
        )

    def test_20_link_recorder_locked(self):
        self.identity_rejected(
            self.link,
            linked_by="Changed reviewer",
        )

    def test_21_link_request_locked(self):
        self.identity_rejected(
            self.link,
            idempotency_key=uuid4(),
        )

    def test_22_valid_delivery_start(self):

        self.start_delivery()

        value = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(value, "in_progress")

    def test_23_valid_delivery_completion(self):

        self.complete_delivery()

        value = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(value, "completed")

    def test_24_draft_cannot_skip_progress(self):

        self.reject(
            self.delivery.update().values(
                status="completed",
                started_at=self.now - timedelta(hours=1),
                completed_at=self.now,
            ),
            "Invalid delivery status transition",
        )

    def test_25_progress_cannot_return_to_draft(self):

        self.start_delivery()

        self.reject(
            self.delivery.update().values(
                status="draft",
            ),
            "Invalid delivery status transition",
        )

    def test_26_completed_cannot_return_to_progress(self):

        self.complete_delivery()

        self.reject(
            self.delivery.update().values(
                status="in_progress",
                completed_at=None,
            ),
            "Invalid delivery status transition",
        )

    def test_27_completed_notes_locked(self):

        self.complete_delivery()

        self.reject(
            self.delivery.update().values(
                notes="Unauthorized change",
            ),
            "Completed delivery documentation is locked",
        )

    def test_28_draft_correction(self):

        self.invalidate(self.delivery)

        self.assertEqual(
            self.db.scalar(
                sa.select(self.delivery.c.status)
            ),
            "entered_in_error",
        )

    def test_29_completed_correction(self):

        self.complete_delivery()

        self.invalidate(self.delivery)

        self.assertEqual(
            self.db.scalar(
                sa.select(self.delivery.c.status)
            ),
            "entered_in_error",
        )

    def test_30_outcome_correction(self):

        self.invalidate(self.outcome)

        self.assertEqual(
            self.db.scalar(
                sa.select(self.outcome.c.record_status)
            ),
            "entered_in_error",
        )

    def test_31_newborn_link_correction(self):

        self.invalidate(self.link)

        self.assertEqual(
            self.db.scalar(
                sa.select(self.link.c.record_status)
            ),
            "entered_in_error",
        )

    def test_32_invalidated_delivery_locked(self):

        self.invalidate(self.delivery)

        self.reject(
            self.delivery.update().values(
                status="draft",
            ),
            "Historical delivery records are immutable",
        )

    def test_33_invalidated_outcome_locked(self):

        self.invalidate(self.outcome)

        self.reject(
            self.outcome.update().values(
                notes="Changed history",
            ),
            "Historical delivery records are immutable",
        )

    def test_34_invalidated_link_locked(self):

        self.invalidate(self.link)

        self.reject(
            self.link.update().values(
                record_status="current",
            ),
            "Historical delivery records are immutable",
        )

    def test_35_delivery_correction_requires_reason(self):

        self.reject(
            self.delivery.update().values(
                status="entered_in_error",
                entered_in_error_at=self.now,
                entered_in_error_by="Reviewer",
            ),
            "Complete correction metadata is required",
        )

    def test_36_outcome_correction_preserves_content(self):

        self.reject(
            self.outcome.update().values(
                record_status="entered_in_error",
                notes="Edited original content",
                **self.correction(),
            ),
            "Original information cannot change",
        )

    def test_37_delivery_correction_preserves_content(self):

        self.reject(
            self.delivery.update().values(
                status="entered_in_error",
                facility="Changed facility",
                **self.correction(),
            ),
            "Original information cannot change",
        )

    def test_38_delivery_delete_prohibited(self):

        self.reject(
            self.delivery.delete(),
            "Permanent delivery record deletion is prohibited",
        )

    def test_39_outcome_delete_prohibited(self):

        self.reject(
            self.outcome.delete(),
            "Permanent delivery record deletion is prohibited",
        )

    def test_40_link_delete_prohibited(self):

        self.reject(
            self.link.delete(),
            "Permanent delivery record deletion is prohibited",
        )

    def test_41_guard_table_allowlist(self):

        with self.assertRaises(ValueError):
            guard_statements("unknown_table")

    def test_42_guard_schema_allowlist(self):

        with self.assertRaises(ValueError):
            guard_statements(
                "delivery_episodes",
                "unknown_schema",
            )

    def test_43_guard_removal_statements(self):

        for table in GUARDED_TABLES:

            statements = guard_removal_statements(
                table,
                "pg_temp",
            )

            for statement in statements:
                self.db.exec_driver_sql(statement)

        self.assertEqual(len(GUARDED_TABLES), 3)

    def test_44_guarded_tables_are_temporary(self):

        for table in GUARDED_TABLES:

            persistence = self.db.scalar(
                sa.text("""
                    SELECT relpersistence
                    FROM pg_class
                    WHERE oid = to_regclass(:name)
                """),
                {"name": "pg_temp." + table},
            )

            self.assertEqual(persistence, "t")

    def test_45_correction_rollback(self):

        with self.db.begin_nested() as savepoint:

            self.invalidate(self.link)

            savepoint.rollback()

        status = self.db.scalar(
            sa.select(self.link.c.record_status)
        )

        self.assertEqual(status, "current")


if __name__ == "__main__":
    unittest.main()