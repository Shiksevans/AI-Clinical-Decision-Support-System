"""Delivery HTTP integration tests using synthetic records and outer rollback."""
import unittest
from datetime import date
from unittest.mock import patch
from uuid import UUID, uuid4
import os
import secrets
from app.models.delivery import NewbornLink

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models.delivery import BirthOutcome
from app.models.fetus import PregnancyFetus
from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode


class CorrectionApiTests(unittest.TestCase):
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
        self.did = UUID(self.path.split("/")[-1])
        self.endpoint = self.path + "/corrections"
        token = secrets.token_urlsafe(36)
        self.enterContext(patch.dict(os.environ, WARDLIGHT_SIM_REVIEWER="Demo reviewer",
                                     WARDLIGHT_SIM_REVIEW_TOKEN=token))
        self.auth = {"Authorization": "Bearer " + token}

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

    def correct(self, **changes):
        body = dict(scope="delivery", reason="Synthetic duplicate", confirm_delivery_id=str(self.did))
        return self.client.post(self.endpoint, headers=self.auth, json=body | changes)

    def history(self):
        return self.client.get(self.endpoint, headers=self.auth)

    def linked(self, outcome):
        baby, link = uuid4(), uuid4()
        self.c.execute(Patient.__table__.insert().values(
            id=baby, medical_record_number="MRN-" + uuid4().hex[:16],
            first_name="Synthetic", last_name="Baby", sex="Female", date_of_birth=date(2024, 10, 10)))
        self.c.execute(NewbornLink.__table__.insert().values(
            id=link, maternal_patient_id=self.p, newborn_patient_id=baby,
            birth_outcome_id=UUID(outcome), linked_by="Test", idempotency_key=uuid4()))
        return str(link)

    def test_disabled(self):
        with patch.dict(os.environ, WARDLIGHT_SIM_REVIEW_TOKEN=""):
            self.assertEqual(self.correct().status_code, 503)
            self.assertEqual(self.history().status_code, 503)

    def test_unauthorized(self):
        self.auth = {}
        self.assertEqual(self.correct().status_code, 401)
        self.assertEqual(self.history().status_code, 401)

    def test_bad_credential(self):
        self.auth = {"Authorization": "Bearer wrong"}
        self.assertEqual(self.correct().status_code, 401)

    def test_empty_history(self):
        response = self.history()
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["records"], [])

    def test_spoof_reviewer(self):
        self.assertEqual(self.correct(corrected_by="Fake").status_code, 422)

    def test_confirmation(self):
        self.assertEqual(self.correct(confirm_delivery_id=str(uuid4())).status_code, 422)

    def test_invalid_reason(self):
        for reason in (" ", "x"*4001, "x\x00"):
            self.assertEqual(self.correct(reason=reason).status_code, 422)

    def test_target_shape(self):
        for params in [dict(scope="invalid"), dict(scope="outcome"), dict(scope="link"),
                       dict(outcome_id=str(uuid4())), dict(scope="link", outcome_id=str(uuid4()))]:
            self.assertEqual(self.correct(**params).status_code, 422)

    def test_wrong_patient(self):
        self.endpoint = self.endpoint.replace(str(self.p), str(uuid4()))
        self.assertEqual(self.correct().status_code, 404)
        self.assertEqual(self.history().status_code, 404)

    def test_wrong_episode(self):
        self.endpoint = self.endpoint.replace(str(self.e), str(uuid4()))
        self.assertEqual(self.correct().status_code, 404)
        self.assertEqual(self.history().status_code, 404)

    def test_draft(self):
        self.assertTrue(self.correct().json()["delivery_invalidated"])
        self.assertEqual(self.client.get(self.base+"/current").status_code, 404)
        self.assertEqual(self.history().json()["records"][0]["corrected_by"], "Demo reviewer")

    def test_repeat(self):
        self.correct()
        self.assertEqual(self.correct().status_code, 409)
        self.assertEqual(len(self.history().json()["records"]), 1)

    def test_bad_outcome(self):
        self.assertEqual(self.correct(scope="outcome", outcome_id=str(uuid4())).status_code, 409)
        self.assertEqual(self.history().json()["records"], [])

    def test_twin_isolation(self):
        one = self.first()["id"]
        two = self.second().json()["id"]
        response = self.correct(scope="outcome", outcome_id=one).json()
        self.assertEqual(response["outcome_ids"], [one])
        self.assertFalse(response["delivery_invalidated"])
        self.assertEqual([o["id"] for o in self.client.get(self.url).json()["outcomes"]], [two])
        self.assertEqual(self.submit(str(uuid4())).status_code, 201)

    def test_link_only(self):
        one = self.first()["id"]
        link = self.linked(one)
        result = self.correct(scope="link", outcome_id=one, link_id=link).json()
        self.assertEqual(result["link_ids"], [link])
        self.assertEqual(result["outcome_ids"], [])
        self.assertEqual(self.history().json()["records"][0]["record_type"], "link")

    def test_cross_twin_link(self):
        one = self.first()["id"]
        two = self.second().json()["id"]
        link = self.linked(one)
        self.assertEqual(self.correct(scope="link", outcome_id=two, link_id=link).status_code, 409)
        self.assertEqual(self.history().json()["records"], [])

    def test_tree(self):
        one = self.first()["id"]
        two = self.second().json()["id"]
        ids = {one, two, self.linked(one), self.linked(two), str(self.did)}
        result = self.correct().json()
        records = self.history().json()["records"]
        self.assertEqual({r["record_id"] for r in records}, ids)
        self.assertEqual({r["corrected_at"] for r in records}, {result["corrected_at"]})
        self.assertTrue(all("idempotency_key" not in r for r in records))

    def test_completed_guard(self):
        one = self.first()["id"]
        self.second()
        self.assertEqual(self.finish(self.path).status_code, 200)
        self.assertEqual(self.correct(scope="outcome", outcome_id=one).status_code, 409)
        self.assertEqual(self.history().json()["records"], [])

    def test_rollback_on_receipt_failure(self):
        self.first()
        with patch("app.routers.delivery_corrections.Receipt.model_validate",
                   side_effect=RuntimeError("fixture")):
            with self.assertRaises(RuntimeError):
                self.correct()
        self.assertEqual(self.history().json()["records"], [])
        self.assertEqual(len(self.client.get(self.url).json()["outcomes"]), 1)

    def test_completed_tree(self):
        self.first()
        self.second()
        self.assertEqual(self.finish(self.path).status_code, 200)
        self.assertEqual(self.correct().status_code, 200)
        self.assertEqual(len(self.history().json()["records"]), 3)
