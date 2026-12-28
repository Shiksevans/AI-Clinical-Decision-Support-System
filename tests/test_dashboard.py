import unittest
from datetime import date, datetime, timezone, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient, ClinicalObservation, AIAssessment
from app.routers import ai


class DashboardTests(unittest.TestCase):
    def setUp(self):
        conn = self.enterContext(engine.connect())
        tx = conn.begin()
        self.addCleanup(lambda: tx.rollback() if tx.is_active else None)
        self.db = self.enterContext(Session(bind=conn, join_transaction_mode="rollback_only"))
        self.enterContext(patch.dict(app.dependency_overrides, {get_db: lambda: self.db}))
        self.client = self.enterContext(TestClient(app))

    def summary(self):
        response = self.client.get("/dashboard/summary")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_totals(self):
        data = self.summary()
        self.assertTrue(data["simulation_only"])
        p = data["patients"]
        self.assertEqual(p["total"], p["active"] + p["inactive"])
        self.assertEqual(data["ai_total"], data["ai_flagged"] + data["ai_unflagged"])
        self.assertLessEqual(data["observations_last_24h"], data["observations_total"])

    def test_saved_counts(self):
        before = self.summary()
        patient = Patient(medical_record_number="MRN-" + uuid4().hex[:14].upper(),
                          first_name="Dashboard", last_name="Synthetic", sex="Male",
                          blood_group="O+", is_active=True, date_of_birth=date(1990, 1, 1))
        self.db.add(patient)
        self.db.flush()
        for days in [2, 0]:
            obs = ClinicalObservation(patient_id=patient.id, heart_rate=82,
                respiratory_rate=18, oxygen_saturation=98, systolic_bp=120,
                diastolic_bp=80, temperature_c=36.7, supplemental_oxygen=False,
                consciousness="A", recorded_at=datetime.now(timezone.utc)-timedelta(days=days))
            self.db.add(obs)
            self.db.flush()
        for version, score in [("demo1", 0.2), ("demo2", 0.7)]:
            self.db.add(AIAssessment(observation_id=obs.id, model_version=version,
                anomaly_score=score, threshold=0.5, feature_effects=[], input_snapshot={}))
        self.db.flush()
        after = self.summary()
        self.assertEqual(after["patients"]["active"], before["patients"]["active"] + 1)
        for key, delta in [("observations_total", 2), ("observations_last_24h", 1),
                           ("ai_total", 2), ("ai_flagged", 1), ("ai_unflagged", 1)]:
            self.assertEqual(after[key], before[key] + delta)

    def test_activity(self):
        response = self.client.get("/dashboard/activity?limit=3")
        self.assertEqual(response.status_code, 200)
        rows = response.json()
        self.assertLessEqual(len(rows), 3)
        times = [datetime.fromisoformat(r["recorded_at"]) for r in rows]
        self.assertEqual(times, sorted(times, reverse=True))
        for row in rows:
            self.assertEqual(row["ai_count"] == 0, row["latest_ai_flagged"] is None)

    def test_limits(self):
        for n in (0, 51):
            self.assertEqual(self.client.get(f"/dashboard/activity?limit={n}").status_code, 422)

    def test_status(self):
        with patch.object(ai, "resources", return_value=({}, {})):
            data = self.client.get("/dashboard/status").json()
            self.assertEqual(data["database"], "available")
            self.assertEqual(data["ai"], "available")

    def test_missing_model(self):
        with patch.object(ai, "resources", side_effect=HTTPException(503)):
            data = self.client.get("/dashboard/status").json()
            self.assertEqual(data["ai"], "unavailable")
            self.summary()
