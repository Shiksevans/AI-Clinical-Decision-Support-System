"""Rollback-only delivery relationship integration tests."""

from datetime import datetime, timezone
from uuid import uuid4
import unittest

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql

from app.database import engine

from app.services.delivery_corrections import (
    DeliveryCorrectionError,
    DeliveryCorrectionReceipt,
    correct_delivery_records,
)

from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.models.fetus import PregnancyFetus

from app.models.delivery import (
    DeliveryEpisode,
    BirthOutcome,
    NewbornLink,
)

from app.models.delivery_guards import guard_statements

from app.models.delivery_relationship_guards import (
    TABLES,
    relationship_guard_statements,
    relationship_guard_removal_statements,
)


class DeliveryRelationshipGuardTests(unittest.TestCase):

    def setUp(self):

        self.db = engine.connect()
        self.addCleanup(self.db.close)

        self.transaction = self.db.begin()
        self.addCleanup(self.rollback_transaction)

        self.assertEqual(
            self.db.dialect.name,
            "postgresql",
        )

        self.db.exec_driver_sql(
            "SET LOCAL lock_timeout = '5s'"
        )

        self.db.exec_driver_sql(
            "SET LOCAL statement_timeout = '30s'"
        )

        self.db.exec_driver_sql(
            "SET LOCAL search_path TO pg_temp, pg_catalog"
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

                statement = str(
                    CreateIndex(index).compile(
                        dialect=dialect
                    )
                )

                self.db.exec_driver_sql(statement)

        for table in TABLES:

            for statement in guard_statements(
                table,
                "pg_temp",
            ):
                self.db.exec_driver_sql(statement)

            for statement in relationship_guard_statements(
                table,
                "pg_temp",
            ):
                self.db.exec_driver_sql(statement)

        self.mother = uuid4()
        self.pregnancy = uuid4()

        self.delivery_id = uuid4()

        self.fetus_a = uuid4()
        self.fetus_b = uuid4()

        self.outcome_a = uuid4()
        self.outcome_b = uuid4()

        self.newborn_a = uuid4()
        self.newborn_b = uuid4()

        self.link_a = uuid4()
        self.link_b = uuid4()

    def rollback_transaction(self):

        if self.transaction.is_active:
            self.transaction.rollback()

    def correction(self):

        return {
            "entered_in_error_at": datetime.now(timezone.utc),
            "entered_in_error_by": "Synthetic reviewer",
            "entered_in_error_reason": "Synthetic correction",
        }

    def add_delivery(self, **changes):

        values = {
            "id": self.delivery_id,
            "patient_id": self.mother,
            "pregnancy_id": self.pregnancy,
            "recorded_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.delivery.insert().values(**values)
        )

    def add_outcome(self, **changes):

        values = {
            "id": self.outcome_a,
            "patient_id": self.mother,
            "pregnancy_id": self.pregnancy,
            "delivery_id": self.delivery_id,
            "fetus_id": self.fetus_a,
            "birth_order": 1,
            "recorded_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.outcome.insert().values(**values)
        )

    def add_link(self, **changes):

        values = {
            "id": self.link_a,
            "maternal_patient_id": self.mother,
            "birth_outcome_id": self.outcome_a,
            "newborn_patient_id": self.newborn_a,
            "linked_by": "Synthetic recorder",
            "idempotency_key": uuid4(),
        }

        values.update(changes)

        self.db.execute(
            self.link.insert().values(**values)
        )

    def invalidate_delivery(self):

        self.db.execute(
            self.delivery.update()
            .where(self.delivery.c.id == self.delivery_id)
            .values(
                status="entered_in_error",
                **self.correction(),
            )
        )

    def invalidate_outcome(self, identity=None):

        self.db.execute(
            self.outcome.update()
            .where(
                self.outcome.c.id == (
                    identity or self.outcome_a
                )
            )
            .values(
                record_status="entered_in_error",
                **self.correction(),
            )
        )

    def invalidate_link(self, identity=None):

        self.db.execute(
            self.link.update()
            .where(
                self.link.c.id == (
                    identity or self.link_a
                )
            )
            .values(
                record_status="entered_in_error",
                **self.correction(),
            )
        )

    def reject(self, operation, message):

        with self.assertRaises(IntegrityError) as caught:

            with self.db.begin_nested():
                operation()

        original = caught.exception.orig

        state = getattr(
            original,
            "sqlstate",
            getattr(original, "pgcode", None),
        )

        self.assertEqual(state, "23514")
        self.assertIn(message, str(original))

    def count(self, table):

        return self.db.scalar(
            sa.select(sa.func.count()).select_from(table)
        )

    def current_count(self, table):

        return self.db.scalar(
            sa.select(sa.func.count())
            .select_from(table)
            .where(table.c.record_status == "current")
        )

    def prepare_single(self):

        self.add_delivery()
        self.add_outcome()
        self.add_link()

    def prepare_twins(self):

        self.prepare_single()

        self.add_outcome(
            id=self.outcome_b,
            fetus_id=self.fetus_b,
            birth_order=2,
        )

        self.add_link(
            id=self.link_b,
            birth_outcome_id=self.outcome_b,
            newborn_patient_id=self.newborn_b,
        )

    def test_01_valid_delivery(self):

        self.add_delivery()

        self.assertEqual(self.count(self.delivery), 1)

    def test_02_valid_outcome(self):

        self.add_delivery()
        self.add_outcome()

        self.assertEqual(self.count(self.outcome), 1)

    def test_03_valid_newborn_link(self):

        self.prepare_single()

        self.assertEqual(self.count(self.link), 1)

    def test_04_missing_delivery_rejected(self):

        self.reject(
            self.add_outcome,
            "Outcome requires a matching current delivery",
        )

    def test_05_wrong_mother_rejected(self):

        self.add_delivery()

        self.reject(
            lambda: self.add_outcome(patient_id=uuid4()),
            "Outcome requires a matching current delivery",
        )

    def test_06_wrong_pregnancy_rejected(self):

        self.add_delivery()

        self.reject(
            lambda: self.add_outcome(pregnancy_id=uuid4()),
            "Outcome requires a matching current delivery",
        )

    def test_07_invalidated_delivery_rejects_outcome(self):

        self.add_delivery()
        self.invalidate_delivery()

        self.reject(
            self.add_outcome,
            "Outcome requires a matching current delivery",
        )

    def test_08_missing_outcome_rejects_link(self):

        self.reject(
            self.add_link,
            "Newborn link requires a matching current outcome",
        )

    def test_09_wrong_link_mother_rejected(self):

        self.add_delivery()
        self.add_outcome()

        self.reject(
            lambda: self.add_link(
                maternal_patient_id=uuid4()
            ),
            "Newborn link requires a matching current outcome",
        )

    def test_10_invalidated_outcome_rejects_link(self):

        self.add_delivery()
        self.add_outcome()
        self.invalidate_outcome()

        self.reject(
            self.add_link,
            "Newborn link requires a matching current outcome",
        )

    def test_11_delivery_with_outcome_cannot_be_invalidated(self):

        self.add_delivery()
        self.add_outcome()

        self.reject(
            self.invalidate_delivery,
            "Delivery has current birth outcomes",
        )

    def test_12_outcome_with_link_cannot_be_invalidated(self):

        self.prepare_single()

        self.reject(
            self.invalidate_outcome,
            "Birth outcome has current newborn links",
        )

    def test_13_link_can_be_invalidated(self):

        self.prepare_single()
        self.invalidate_link()

        self.assertEqual(self.current_count(self.link), 0)
        self.assertEqual(self.count(self.link), 1)

    def test_14_outcome_after_link_correction(self):

        self.prepare_single()

        self.invalidate_link()
        self.invalidate_outcome()

        self.assertEqual(self.current_count(self.outcome), 0)

    def test_15_complete_correction_sequence(self):

        self.prepare_single()

        self.invalidate_link()
        self.invalidate_outcome()
        self.invalidate_delivery()

        status = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(status, "entered_in_error")
        self.assertEqual(self.current_count(self.link), 0)
        self.assertEqual(self.current_count(self.outcome), 0)

    def test_16_original_records_preserved(self):

        self.prepare_single()

        self.invalidate_link()
        self.invalidate_outcome()
        self.invalidate_delivery()

        self.assertEqual(self.count(self.delivery), 1)
        self.assertEqual(self.count(self.outcome), 1)
        self.assertEqual(self.count(self.link), 1)

    def test_17_independent_twin_registration(self):

        self.prepare_twins()

        self.assertEqual(self.current_count(self.outcome), 2)
        self.assertEqual(self.current_count(self.link), 2)

    def test_18_twin_link_independence(self):

        self.prepare_twins()
        self.invalidate_link(self.link_a)

        remaining = self.db.scalar(
            sa.select(self.link.c.newborn_patient_id)
            .where(self.link.c.record_status == "current")
        )

        self.assertEqual(remaining, self.newborn_b)

    def test_19_twin_outcome_independence(self):

        self.prepare_twins()

        self.invalidate_link(self.link_a)
        self.invalidate_outcome(self.outcome_a)

        remaining = self.db.scalar(
            sa.select(self.outcome.c.fetus_id)
            .where(
                self.outcome.c.record_status == "current"
            )
        )

        self.assertEqual(remaining, self.fetus_b)

    def test_20_remaining_twin_blocks_delivery_correction(self):

        self.prepare_twins()

        self.invalidate_link(self.link_a)
        self.invalidate_outcome(self.outcome_a)

        self.reject(
            self.invalidate_delivery,
            "Delivery has current birth outcomes",
        )

    def test_21_both_twins_corrected(self):

        self.prepare_twins()

        self.invalidate_link(self.link_a)
        self.invalidate_link(self.link_b)

        self.invalidate_outcome(self.outcome_a)
        self.invalidate_outcome(self.outcome_b)

        self.invalidate_delivery()

        self.assertEqual(self.count(self.outcome), 2)
        self.assertEqual(self.count(self.link), 2)

        self.assertEqual(self.current_count(self.outcome), 0)
        self.assertEqual(self.current_count(self.link), 0)

    def test_22_replacement_delivery(self):

        self.add_delivery()
        self.invalidate_delivery()

        self.add_delivery(id=uuid4())

        self.assertEqual(self.count(self.delivery), 2)

    def test_23_replacement_outcome(self):

        self.add_delivery()
        self.add_outcome()

        self.invalidate_outcome()

        self.add_outcome(id=uuid4())

        self.assertEqual(self.count(self.outcome), 2)
        self.assertEqual(self.current_count(self.outcome), 1)

    def test_24_replacement_newborn_link(self):

        self.prepare_single()
        self.invalidate_link()

        self.add_link(
            id=uuid4(),
            newborn_patient_id=self.newborn_b,
        )

        self.assertEqual(self.count(self.link), 2)
        self.assertEqual(self.current_count(self.link), 1)

    def test_25_new_invalidated_delivery_rejected(self):

        self.reject(
            lambda: self.add_delivery(
                status="entered_in_error",
                **self.correction(),
            ),
            "New delivery cannot start as invalidated",
        )

    def test_26_new_invalidated_outcome_rejected(self):

        self.add_delivery()

        self.reject(
            lambda: self.add_outcome(
                record_status="entered_in_error",
                **self.correction(),
            ),
            "New outcome must be current",
        )

    def test_27_new_invalidated_link_rejected(self):

        self.add_delivery()
        self.add_outcome()

        self.reject(
            lambda: self.add_link(
                record_status="entered_in_error",
                **self.correction(),
            ),
            "New newborn link must be current",
        )

    def test_28_full_correction_rollback(self):

        self.prepare_twins()

        with self.db.begin_nested() as savepoint:

            self.invalidate_link(self.link_a)
            self.invalidate_link(self.link_b)

            self.invalidate_outcome(self.outcome_a)
            self.invalidate_outcome(self.outcome_b)

            self.invalidate_delivery()

            savepoint.rollback()

        self.assertEqual(self.current_count(self.outcome), 2)
        self.assertEqual(self.current_count(self.link), 2)

        status = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(status, "draft")

    def test_29_failed_correction_preserves_state(self):

        self.prepare_twins()

        self.reject(
            self.invalidate_delivery,
            "Delivery has current birth outcomes",
        )

        self.assertEqual(self.current_count(self.outcome), 2)
        self.assertEqual(self.current_count(self.link), 2)

    def test_30_invalid_table_name(self):

        with self.assertRaises(ValueError):
            relationship_guard_statements(
                "unknown_table"
            )

    def test_31_invalid_schema_name(self):

        with self.assertRaises(ValueError):
            relationship_guard_statements(
                "birth_outcomes",
                "unknown_schema",
            )

    def test_32_relationship_trigger_removal(self):

        for table in TABLES:

            for statement in (
                relationship_guard_removal_statements(
                    table,
                    "pg_temp",
                )
            ):
                self.db.exec_driver_sql(statement)

        self.assertEqual(len(TABLES), 3)

    def test_33_temporary_table_isolation(self):

        for table in TABLES:

            persistence = self.db.scalar(
                sa.text("""
                    SELECT relpersistence
                    FROM pg_class
                    WHERE oid = to_regclass(:name)
                """),
                {"name": "pg_temp." + table},
            )

            self.assertEqual(persistence, "t")

    def test_34_invalidated_outcome_remains_locked(self):

        self.add_delivery()
        self.add_outcome()
        self.invalidate_outcome()

        self.reject(
            lambda: self.db.execute(
                self.outcome.update().values(
                    record_status="current"
                )
            ),
            "Historical delivery records are immutable",
        )

    def test_35_invalidated_link_remains_locked(self):

        self.prepare_single()
        self.invalidate_link()

        self.reject(
            lambda: self.db.execute(
                self.link.update().values(
                    record_status="current"
                )
            ),
            "Historical delivery records are immutable",
        )



    def correct(self, scope="delivery", **changes):

        values = {
            "patient_id": self.mother,
            "pregnancy_id": self.pregnancy,
            "delivery_id": self.delivery_id,
            "scope": scope,
            "corrected_by": "Synthetic reviewer",
            "reason": "Synthetic documentation correction",
        }

        if scope in ("outcome", "link"):
            values["outcome_id"] = self.outcome_a

        if scope == "link":
            values["link_id"] = self.link_a

        values.update(changes)

        return correct_delivery_records(
            self.db,
            **values,
        )

    def service_reject(self, code, **changes):

        with self.assertRaises(
            DeliveryCorrectionError
        ) as caught:

            self.correct(**changes)

        self.assertEqual(
            caught.exception.code,
            code,
        )

    def test_36_service_link_correction(self):

        self.prepare_single()

        receipt = self.correct("link")

        self.assertIsInstance(
            receipt,
            DeliveryCorrectionReceipt,
        )

        self.assertEqual(
            receipt.link_ids,
            (self.link_a,),
        )

        self.assertEqual(receipt.outcome_ids, ())
        self.assertFalse(receipt.delivery_invalidated)
        self.assertEqual(self.current_count(self.link), 0)
        self.assertEqual(self.current_count(self.outcome), 1)

    def test_37_service_outcome_correction(self):

        self.prepare_single()

        receipt = self.correct("outcome")

        self.assertEqual(
            receipt.outcome_ids,
            (self.outcome_a,),
        )

        self.assertEqual(receipt.link_ids, (self.link_a,))
        self.assertFalse(receipt.delivery_invalidated)
        self.assertEqual(self.current_count(self.outcome), 0)
        self.assertEqual(self.current_count(self.link), 0)

    def test_38_service_entire_delivery(self):

        self.prepare_twins()

        receipt = self.correct()

        self.assertTrue(receipt.delivery_invalidated)

        self.assertEqual(
            set(receipt.outcome_ids),
            {self.outcome_a, self.outcome_b},
        )

        self.assertEqual(
            set(receipt.link_ids),
            {self.link_a, self.link_b},
        )

        self.assertEqual(self.current_count(self.outcome), 0)
        self.assertEqual(self.current_count(self.link), 0)

        status = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(status, "entered_in_error")

    def test_39_service_preserves_other_twin(self):

        self.prepare_twins()

        self.correct("outcome")

        remaining_outcome = self.db.scalar(
            sa.select(self.outcome.c.id)
            .where(
                self.outcome.c.record_status == "current"
            )
        )

        remaining_link = self.db.scalar(
            sa.select(self.link.c.id)
            .where(
                self.link.c.record_status == "current"
            )
        )

        self.assertEqual(remaining_outcome, self.outcome_b)
        self.assertEqual(remaining_link, self.link_b)

    def test_40_service_wrong_mother(self):

        self.prepare_single()

        self.service_reject(
            "delivery_not_found",
            patient_id=uuid4(),
        )

        self.assertEqual(self.current_count(self.link), 1)

    def test_41_service_wrong_pregnancy(self):

        self.prepare_single()

        self.service_reject(
            "delivery_not_found",
            pregnancy_id=uuid4(),
        )

    def test_42_service_unknown_delivery(self):

        self.prepare_single()

        self.service_reject(
            "delivery_not_found",
            delivery_id=uuid4(),
        )

    def test_43_service_wrong_outcome(self):

        self.prepare_twins()

        self.service_reject(
            "outcome_not_current",
            scope="outcome",
            outcome_id=uuid4(),
        )

        self.assertEqual(self.current_count(self.outcome), 2)

    def test_44_service_wrong_twin_link(self):

        self.prepare_twins()

        self.service_reject(
            "link_not_current",
            scope="link",
            link_id=self.link_b,
        )

        self.assertEqual(self.current_count(self.link), 2)

    def test_45_service_blank_reason(self):

        self.prepare_single()

        self.service_reject(
            "invalid_reason",
            reason="   ",
        )

    def test_46_service_blank_reviewer(self):

        self.prepare_single()

        self.service_reject(
            "invalid_corrected_by",
            corrected_by="   ",
        )

    def test_47_service_invalid_scope(self):

        self.prepare_single()

        self.service_reject(
            "invalid_scope",
            scope="unsupported",
        )

    def test_48_service_repeat_delivery_correction(self):

        self.prepare_single()

        self.correct()

        self.service_reject(
            "delivery_already_invalidated"
        )

    def test_49_service_repeat_outcome_correction(self):

        self.prepare_single()

        self.correct("outcome")

        self.service_reject(
            "outcome_not_current",
            scope="outcome",
        )

    def test_50_service_repeat_link_correction(self):

        self.prepare_single()

        self.correct("link")

        self.service_reject(
            "link_not_current",
            scope="link",
        )

    def test_51_service_shared_timestamp(self):

        self.prepare_single()

        receipt = self.correct()

        for table in [
            self.delivery,
            self.outcome,
            self.link,
        ]:

            row = self.db.execute(
                sa.select(table)
            ).mappings().one()

            self.assertEqual(
                row["entered_in_error_at"],
                receipt.corrected_at,
            )

            self.assertEqual(
                row["entered_in_error_by"],
                receipt.corrected_by,
            )

            self.assertEqual(
                row["entered_in_error_reason"],
                receipt.reason,
            )

    def test_52_service_preserves_history(self):

        self.prepare_twins()

        self.correct()

        self.assertEqual(self.count(self.delivery), 1)
        self.assertEqual(self.count(self.outcome), 2)
        self.assertEqual(self.count(self.link), 2)

    def test_53_service_outer_rollback(self):

        self.prepare_twins()

        with self.db.begin_nested() as savepoint:

            self.correct()

            self.assertEqual(
                self.current_count(self.outcome),
                0,
            )

            savepoint.rollback()

        self.assertEqual(self.current_count(self.outcome), 2)
        self.assertEqual(self.current_count(self.link), 2)

        self.assertEqual(
            self.db.scalar(
                sa.select(self.delivery.c.status)
            ),
            "draft",
        )

    def test_54_service_failure_rolls_back_children(self):

        self.prepare_twins()

        self.db.exec_driver_sql("""
            CREATE FUNCTION pg_temp.wl_test_fail_delivery()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $test$
            BEGIN
                RAISE EXCEPTION
                    'Synthetic final-stage failure'
                    USING ERRCODE = '23514';
            END;
            $test$
        """)

        self.db.exec_driver_sql("""
            CREATE TRIGGER zz_test_fail_delivery
            BEFORE UPDATE
            ON pg_temp.delivery_episodes
            FOR EACH ROW
            EXECUTE FUNCTION pg_temp.wl_test_fail_delivery()
        """)

        with self.assertRaises(IntegrityError) as caught:
            self.correct()

        self.assertIn(
            "Synthetic final-stage failure",
            str(caught.exception.orig),
        )

        self.assertEqual(self.current_count(self.outcome), 2)
        self.assertEqual(self.current_count(self.link), 2)

        status = self.db.scalar(
            sa.select(self.delivery.c.status)
        )

        self.assertEqual(status, "draft")

    def test_55_service_delivery_without_children(self):

        self.add_delivery()

        receipt = self.correct()

        self.assertTrue(receipt.delivery_invalidated)
        self.assertEqual(receipt.outcome_ids, ())
        self.assertEqual(receipt.link_ids, ())


if __name__ == "__main__":
    unittest.main()