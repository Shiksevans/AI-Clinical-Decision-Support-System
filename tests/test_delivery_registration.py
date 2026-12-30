"""Synthetic PostgreSQL tests. Every fixture runs inside an outer rollback."""
import unittest
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from app.database import engine
from app.services.delivery_registration import (
    D, E, F, O, P, DeliveryRegistrationError, complete_delivery, register_delivery,
    start_delivery,
)


class DeliveryRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.c = engine.connect()
        self.addCleanup(self.c.close)
        self.tx = self.c.begin()
        self.addCleanup(self.c.rollback)
        self.p, self.e, self.key = uuid4(), uuid4(), uuid4()
        self.start = datetime(2024, 10, 10, 9, tzinfo=timezone.utc)
        self.end = self.start + timedelta(hours=2)
        self.c.execute(P.insert().values(
            id=self.p, medical_record_number="MRN-" + uuid4().hex[:16],
            first_name="Synthetic", last_name="Delivery", sex="Female",
            date_of_birth=date(1990, 1, 1)))
        self.c.execute(E.insert().values(
            id=self.e, patient_id=self.p, status="active", fetal_count=2,
            last_menstrual_period=date(2024, 1, 1), recorded_by="Test",
            simulation_only=True))
        self.ids = [uuid4(), uuid4()]
        for n, identity in enumerate(self.ids, 1):
            self.c.execute(F.insert().values(
                id=identity, pregnancy_id=self.e, fetus_number=n,
                identifier_label=f"Demo {n}", recorded_by="Test",
                status="active", simulation_only=True))

    def draft(self, **changes):
        args = dict(patient_id=self.p, pregnancy_id=self.e,
                    idempotency_key=self.key, recorded_by="Test")
        return register_delivery(self.c, **(args | changes))

    def begin(self, at=None):
        return start_delivery(self.c, patient_id=self.p, pregnancy_id=self.e,
                              delivery_id=self.draft()["id"], started_at=at or self.start)

    def finish(self, at=None):
        return complete_delivery(self.c, patient_id=self.p, pregnancy_id=self.e,
                                 delivery_id=self.draft()["id"], completed_at=at or self.end)

    def outcome(self, i, **changes):
        params = dict(patient_id=self.p, pregnancy_id=self.e,
                      delivery_id=self.draft()["id"], fetus_id=self.ids[i],
                      birth_order=2-i, recorded_by="Test", idempotency_key=uuid4(),
                      birth_at=self.start + timedelta(minutes=30-i),
                      outcome_code="synthetic", simulation_only=True)
        self.c.execute(O.insert().values(**(params | changes)))

    def reject(self, code, func, *args, **kwargs):
        with self.assertRaises(DeliveryRegistrationError) as exc:
            func(*args, **kwargs)
        self.assertEqual(exc.exception.code, code)

    def test_draft(self):
        row = self.draft()
        self.assertEqual(row["status"], "draft")
        self.assertTrue(row["simulation_only"])

    def test_retry(self):
        self.assertEqual(self.draft(), self.draft(recorded_by=" Test "))

    def test_changed_payload(self):
        self.draft()
        self.reject("request_conflict", self.draft, facility="Other")

    def test_duplicate(self):
        self.draft()
        self.reject("delivery_exists", self.draft, idempotency_key=uuid4())

    def test_wrong_owner(self):
        self.reject("pregnancy_not_found", self.draft, pregnancy_id=uuid4())

    def test_unknown_patient(self):
        self.reject("patient_not_found", self.draft, patient_id=uuid4())

    def test_inactive(self):
        self.c.execute(P.update().where(P.c.id == self.p).values(is_active=False))
        self.reject("inactive_patient", self.draft)

    def test_closed(self):
        self.c.execute(E.update().where(E.c.id == self.e).values(status="closed"))
        self.reject("inactive_pregnancy", self.draft)

    def test_bad_key(self):
        self.reject("invalid_identity", self.draft, idempotency_key="invalid")

    def test_blank(self):
        self.reject("invalid_text", self.draft, recorded_by="   ")

    def test_facility(self):
        self.reject("text_too_long", self.draft, facility="x"*161)

    def test_naive(self):
        self.reject("timezone_required", self.begin, self.start.replace(tzinfo=None))

    def test_future(self):
        self.reject("future_time", self.begin, datetime.now(timezone.utc)+timedelta(days=1))

    def test_history(self):
        self.reject("before_pregnancy", self.begin, self.start.replace(year=2023))

    def test_eat_boundary(self):
        at = datetime(2023, 12, 31, 21, tzinfo=timezone.utc)
        self.assertEqual(self.begin(at)["started_at"], at)

    def test_missing_boundary(self):
        self.c.execute(E.update().where(E.c.id == self.e).values(last_menstrual_period=None))
        self.reject("before_pregnancy", self.begin)

    def test_start_retry(self):
        self.assertEqual(self.begin()["status"], "in_progress")
        self.assertEqual(self.begin()["started_at"], self.start)

    def test_change_start(self):
        self.begin()
        self.reject("timestamp_conflict", self.begin, self.end)

    def test_skip_start(self):
        self.reject("invalid_transition", self.finish)

    def test_reverse(self):
        self.begin()
        self.reject("reversed_time", self.finish, self.start-timedelta(hours=1))

    def test_incomplete_twins(self):
        self.begin()
        self.outcome(0)
        self.reject("outcomes_incomplete", self.finish)
        self.assertEqual(self.draft()["status"], "in_progress")

    def test_unknown_count(self):
        self.begin()
        self.c.execute(E.update().where(E.c.id == self.e).values(fetal_count=None))
        self.reject("identity_count_mismatch", self.finish)

    def test_missing_code(self):
        self.begin()
        self.outcome(0, outcome_code=None)
        self.outcome(1)
        self.reject("outcome_code_required", self.finish)

    def test_bad_order(self):
        self.begin()
        self.outcome(0, birth_order=3)
        self.outcome(1)
        self.reject("invalid_birth_order", self.finish)

    def test_outside_window(self):
        self.begin()
        self.outcome(0, birth_at=self.end+timedelta(minutes=1))
        self.outcome(1)
        self.reject("invalid_birth_time", self.finish)

    def test_reverse_twins_and_completion_replay(self):
        self.begin()
        self.outcome(1)
        self.outcome(0)
        self.assertEqual(self.finish()["status"], "completed")
        self.assertEqual(self.finish()["completed_at"], self.end)
        self.reject("timestamp_conflict", self.finish, self.start)
        self.assertEqual(self.c.scalar(E.select().with_only_columns(E.c.status).where(
            E.c.id == self.e)), "active")

    def test_rollback(self):
        identity = self.begin()["id"]
        self.tx.rollback()
        self.assertIsNone(self.c.scalar(D.select().where(D.c.id == identity)))

    def test_contradictory_times(self):
        self.begin()
        self.outcome(0, birth_at=self.start)
        self.outcome(1)
        self.reject("birth_order_time_conflict", self.finish)

    def test_missing_delivery(self):
        self.reject("delivery_not_found", start_delivery, self.c,
                    patient_id=self.p, pregnancy_id=self.e,
                    delivery_id=uuid4(), started_at=self.start)

    def test_singleton(self):
        self.c.execute(E.update().where(E.c.id == self.e).values(fetal_count=1))
        self.c.execute(F.update().where(F.c.id == self.ids[1]).values(status="entered_in_error"))
        self.begin()
        self.outcome(0, birth_order=1)
        self.assertEqual(self.finish()["status"], "completed")
