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


class BirthOutcomeTests(unittest.TestCase):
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
            id=self.e, patient_id=self.p, status="active", fetal_count=2,
            last_menstrual_period=date(2024, 1, 1), recorded_by="Test", simulation_only=True))
        c.execute(PregnancyFetus.__table__.insert().values(
            id=self.f, pregnancy_id=self.e, fetus_number=1, identifier_label="Demo",
            identified_on=date(2024, 1, 1), status="active", recorded_by="Test", simulation_only=True))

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
        self.b = uuid4()
        c.execute(PregnancyFetus.__table__.insert().values(
            id=self.b, pregnancy_id=self.e, fetus_number=2, identifier_label="Demo B",
            identified_on=date(2024, 1, 1), status="active", recorded_by="Test", simulation_only=True))
        self.path = self.draft()
        self.url = self.path + "/outcomes"
        self.key = str(uuid4())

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

    def submit(self, key=None, **changes):
        body = dict(fetus_id=str(self.b), birth_order=1, outcome_code="synthetic",
                    birth_at=self.time, recorded_by="Test")
        return self.client.post(self.url, json=body | changes,
                                headers={"Idempotency-Key": key or self.key})

    def ready(self):
        self.assertEqual(self.start(self.path).status_code, 200)

    def first(self):
        self.ready()
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def second(self):
        return self.submit(str(uuid4()), fetus_id=str(self.f), birth_order=2)

    def test_empty(self):
        self.assertEqual(self.client.get(self.url).json()["outcomes"], [])

    def test_draft(self):
        self.assertEqual(self.submit().status_code, 409)

    def test_twins(self):
        self.first()
        self.assertEqual(self.second().status_code, 201)
        rows = self.client.get(self.url).json()["outcomes"]
        self.assertEqual([r["fetus_id"] for r in rows], [str(self.b), str(self.f)])
        self.assertEqual(self.finish(self.path).status_code, 200)

    def test_partial(self):
        self.first()
        self.assertEqual(self.finish(self.path).status_code, 409)

    def test_replay(self):
        row = self.first()
        replay = self.submit(birth_at="2024-10-10T09:00:00Z")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(row, replay.json())
        self.assertNotIn("idempotency_key", row)

    def test_replay_completed(self):
        self.first()
        self.second()
        self.assertEqual(self.finish(self.path).status_code, 200)
        self.assertEqual(self.submit().status_code, 200)
        self.assertEqual(self.submit(str(uuid4())).status_code, 409)

    def test_changed_payload(self):
        self.first()
        self.assertEqual(self.submit(notes="different").status_code, 409)

    def test_duplicate_order(self):
        self.first()
        self.assertEqual(self.submit(str(uuid4()), fetus_id=str(self.f)).status_code, 409)
        self.assertEqual(len(self.client.get(self.url).json()["outcomes"]), 1)

    def test_duplicate_fetus(self):
        self.first()
        self.assertEqual(self.submit(str(uuid4()), birth_order=2).status_code, 409)

    def test_wrong_patient(self):
        self.first()
        self.url = self.url.replace(str(self.p), str(uuid4()))
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.submit().status_code, 404)

    def test_wrong_episode(self):
        self.ready()
        self.url = self.url.replace(str(self.e), str(uuid4()))
        self.assertEqual(self.submit().status_code, 404)

    def test_other_fetus(self):
        self.ready()
        self.assertEqual(self.submit(fetus_id=str(uuid4())).status_code, 404)

    def test_bad_order(self):
        self.ready()
        for value in (0, -1, 3, True, 1.5):
            self.assertEqual(self.submit(birth_order=value).status_code, 422)

    def test_bad_weight(self):
        self.ready()
        for value in (0, -1, "1.123", "NaN"):
            self.assertEqual(self.submit(birth_weight_g=value).status_code, 422)

    def test_weight(self):
        self.ready()
        result = self.submit(birth_weight_g="3000.25", delivery_method_code="demo")
        self.assertEqual(result.json()["birth_weight_g"], "3000.25")

    def test_before_start(self):
        self.ready()
        self.assertEqual(self.submit(birth_at="2024-10-10T08:59:00Z").status_code, 422)

    def test_future(self):
        self.ready()
        self.assertEqual(self.submit(birth_at="2099-10-10T09:00:00Z").status_code, 422)

    def test_no_offset(self):
        self.ready()
        self.assertEqual(self.submit(birth_at="2024-10-10T09:00:00").status_code, 422)

    def test_forbidden_fields(self):
        self.ready()
        self.assertEqual(self.submit(simulation_only=False).status_code, 422)

    def test_blank_code(self):
        self.ready()
        self.assertEqual(self.submit(outcome_code=" ").status_code, 422)

    def test_no_key(self):
        self.ready()
        self.assertEqual(self.client.post(self.url, json=dict(
            fetus_id=str(self.b), birth_order=1, outcome_code="demo",
            birth_at=self.time, recorded_by="Test")).status_code, 422)

    def test_reverse_entry(self):
        self.ready()
        self.assertEqual(self.second().status_code, 201)
        self.assertEqual(self.submit().status_code, 201)
        rows = self.client.get(self.url).json()["outcomes"]
        self.assertEqual([r["birth_order"] for r in rows], [1, 2])

    def test_order_times(self):
        self.ready()
        self.assertEqual(self.second().status_code, 201)
        self.assertEqual(self.submit(birth_at="2024-10-10T09:01:00Z").status_code, 422)

    def test_inactive_fetus(self):
        self.ready()
        f = PregnancyFetus.__table__
        self.c.execute(f.update().where(f.c.id == self.b).values(status="ended"))
        self.assertEqual(self.submit().status_code, 409)
