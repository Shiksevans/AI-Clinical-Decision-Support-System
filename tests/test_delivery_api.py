"""Delivery HTTP integration tests using synthetic records and outer rollback."""
import unittest
from datetime import date
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models.delivery import BirthOutcome
from app.models.fetus import PregnancyFetus
from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode


class DeliveryApiTests(unittest.TestCase):
    def setUp(self):
        c = self.enterContext(engine.connect())
        c.begin()
        self.addCleanup(c.rollback)
        self.c = c
        self.p, self.e, self.f = uuid4(), uuid4(), uuid4()
        c.execute(Patient.__table__.insert().values(
            id=self.p, medical_record_number="MRN-" + uuid4().hex[:16],
            first_name="Simulation", last_name="Delivery", sex="Female",
            date_of_birth=date(1990, 1, 1)))
        c.execute(PregnancyEpisode.__table__.insert().values(
            id=self.e, patient_id=self.p, status="active", fetal_count=1,
            last_menstrual_period=date(2024, 1, 1), recorded_by="Test", simulation_only=True))
        c.execute(PregnancyFetus.__table__.insert().values(
            id=self.f, pregnancy_id=self.e, fetus_number=1, identifier_label="Demo",
            status="active", recorded_by="Test", simulation_only=True))

        def session():
            with Session(bind=c, join_transaction_mode="create_savepoint") as db:
                yield db

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: session}))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.base = f"/patients/{self.p}/pregnancies/{self.e}/deliveries"
        self.headers = {"Idempotency-Key": str(uuid4())}
        self.body = {"recorded_by": "Test"}
        self.time = "2024-10-10T12:00:00+03:00"

    def create(self, **changes):
        return self.client.post(self.base, headers=self.headers, json=self.body | changes)

    def draft(self):
        result = self.create()
        self.assertEqual(result.status_code, 201, result.text)
        return self.base + "/" + result.json()["id"]

    def start(self, path):
        return self.client.post(path+"/start", json={"started_at": self.time})

    def finish(self, path):
        return self.client.post(path+"/complete", json={"completed_at": self.time})

    def test_empty(self):
        self.assertEqual(self.client.get(self.base+"/current").status_code, 404)

    def test_view(self):
        path = self.draft()
        row = self.client.get(self.base+"/current").json()
        self.assertTrue(path.endswith(row["id"]))
        self.assertEqual(row["status"], "draft")
        self.assertTrue(row["simulation_only"])
        self.assertNotIn("idempotency_key", row)

    def test_replay(self):
        path = self.draft()
        replay = self.create()
        self.assertEqual(replay.status_code, 200)
        self.assertTrue(path.endswith(replay.json()["id"]))

    def test_changed_payload(self):
        self.draft()
        self.assertEqual(self.create(notes="changed").status_code, 409)

    def test_duplicate(self):
        self.draft()
        self.headers["Idempotency-Key"] = str(uuid4())
        self.assertEqual(self.create().status_code, 409)

    def test_missing_key(self):
        self.headers.clear()
        self.assertEqual(self.create().status_code, 422)

    def test_invalid_key(self):
        self.headers["Idempotency-Key"] = "bad"
        self.assertEqual(self.create().status_code, 422)

    def test_forbidden_fields(self):
        for key in ("status", "patient_id", "simulation_only", "pregnancy_id"):
            self.assertEqual(self.create(**{key: False}).status_code, 422)

    def test_blank_recorder(self):
        self.assertEqual(self.create(recorded_by=" ").status_code, 422)

    def test_wrong_patient(self):
        self.draft()
        other = self.base.replace(str(self.p), str(uuid4()))
        self.assertEqual(self.client.get(other+"/current").status_code, 404)

    def test_wrong_pregnancy(self):
        path = self.draft().replace(str(self.e), str(uuid4()))
        self.assertEqual(self.start(path).status_code, 404)

    def test_missing_delivery(self):
        self.assertEqual(self.start(self.base+"/"+str(uuid4())).status_code, 404)

    def test_offset_required(self):
        path = self.draft()
        self.time = "2024-10-10T12:00:00"
        self.assertEqual(self.start(path).status_code, 422)

    def test_start_replay(self):
        path = self.draft()
        self.assertEqual(self.start(path).json()["status"], "in_progress")
        self.time = "2024-10-10T09:00:00Z"
        self.assertEqual(self.start(path).status_code, 200)

    def test_start_conflict(self):
        path = self.draft()
        self.start(path)
        self.time = "2024-10-10T13:00:00+03:00"
        self.assertEqual(self.start(path).status_code, 409)

    def test_no_direct_completion(self):
        self.assertEqual(self.finish(self.draft()).status_code, 409)

    def test_missing_outcomes(self):
        path = self.draft()
        self.start(path)
        self.assertEqual(self.finish(path).json()["detail"]["code"], "outcomes_incomplete")
        self.assertEqual(self.client.get(self.base+"/current").json()["status"], "in_progress")

    def test_complete(self):
        from datetime import datetime
        from uuid import UUID
        path = self.draft()
        self.assertEqual(self.start(path).status_code, 200)
        self.c.execute(BirthOutcome.__table__.insert().values(
            patient_id=self.p, pregnancy_id=self.e, fetus_id=self.f,
            delivery_id=UUID(path.split("/")[-1]), birth_order=1,
            birth_at=datetime.fromisoformat(self.time), outcome_code="synthetic",
            simulation_only=True, recorded_by="Test", idempotency_key=uuid4()))
        self.assertEqual(self.finish(path).json()["status"], "completed")
        self.assertEqual(self.finish(path).status_code, 200)
