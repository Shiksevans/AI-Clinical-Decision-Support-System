"""Synthetic integration tests with a rollback-only outer transaction."""
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.ml.dataset import FEATURES, generate
from app.ml.train import train
from app.models import AIAssessment, ClinicalObservation, Patient
from app.routers import ai
from app.services.ai_assessment import assess_observation


class AssessmentServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = generate(rows=10000, seed=42)
        model, _ = train(df)
        cls.bundle = dict(model=model, version="1.1.0", threshold=0.55, features=FEATURES)
        cls.reference = df.loc[df["split"] == "train", FEATURES].median().to_dict()

    def setUp(self):
        connection = self.enterContext(engine.connect())
        self.addCleanup(connection.begin().rollback)
        self.db = self.enterContext(Session(bind=connection, join_transaction_mode="rollback_only"))
        patient = Patient(medical_record_number="MRN-" + uuid4().hex[:14].upper(),
                          first_name="Test", last_name="Synthetic", sex="Male",
                          blood_group="O+", is_active=True, date_of_birth=date(1990, 5, 15))
        self.db.add(patient)
        self.db.flush()
        obs = ClinicalObservation(
            patient_id=patient.id, heart_rate=109, respiratory_rate=26,
            oxygen_saturation=90, systolic_bp=131, diastolic_bp=88,
            temperature_c=Decimal("36.8"), supplemental_oxygen=False,
            consciousness="A", recorded_at=datetime.now(timezone.utc))
        self.db.add(obs)
        self.db.flush()
        self.oid = obs.id

    def save(self):
        return assess_observation(self.db, self.oid, self.bundle, self.reference)

    def test_snapshot(self):
        row = self.save()
        self.assertEqual(set(row.input_snapshot), set(FEATURES))
        self.assertEqual(row.input_snapshot["temperature_c"], 36.8)
        self.assertCountEqual([e["feature"] for e in row.feature_effects], FEATURES)
        self.assertEqual(row.flagged, row.anomaly_score > row.threshold)
        self.assertTrue(row.simulation_only)

    def test_repeat(self):
        first = self.save()
        with patch("app.services.ai_assessment.explain", side_effect=AssertionError):
            self.assertEqual(first.id, self.save().id)

    def test_missing(self):
        self.assertIsNone(assess_observation(self.db, uuid4(), self.bundle, self.reference))

    def test_failure(self):
        with patch("app.services.ai_assessment.explain", side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.save()
        self.assertIsNone(self.db.scalar(select(AIAssessment).where(
            AIAssessment.observation_id == self.oid)))

    def test_rollback(self):
        nested = self.db.begin_nested()
        key = self.save().id
        nested.rollback()
        self.assertIsNone(self.db.get(AIAssessment, key))

    def test_api_replay(self):
        with patch.dict(app.dependency_overrides, {get_db: lambda: self.db}), \
             patch.object(ai, "resources", return_value=(self.bundle, self.reference)), \
             TestClient(app) as client:
            url = f"/ai/observations/{self.oid}/assessment"
            first = client.post(url)
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()["observation_id"], str(self.oid))
            self.assertEqual(first.json(), client.post(url).json())
