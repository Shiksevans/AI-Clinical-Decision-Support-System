import unittest

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient


class ObservationAPITests(unittest.TestCase):

    def setUp(self):

        self.connection = engine.connect()
        self.addCleanup(self.connection.close)

        self.transaction = self.connection.begin()
        self.addCleanup(self.transaction.rollback)

        self.db = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
        )

        self.addCleanup(self.db.close)

        def override_get_db():
            yield self.db

        original_overrides = app.dependency_overrides.copy()

        def restore_overrides():
            app.dependency_overrides.clear()
            app.dependency_overrides.update(
                original_overrides
            )

        self.addCleanup(restore_overrides)

        app.dependency_overrides[get_db] = override_get_db

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Test",
            last_name="Clinical",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        self.patient_id = str(self.patient.id)

        self.url = (
            f"/patients/{self.patient_id}/observations"
        )

        self.payload = {
            "heart_rate": 82,
            "respiratory_rate": 18,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "temperature_c": 36.7,
            "supplemental_oxygen": False,
            "consciousness": "A",
            "notes": "Synthetic API test",
        }

    def create_observation(self, **overrides):

        payload = self.payload.copy()
        payload.update(overrides)

        response = self.client.post(
            self.url,
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        return response.json()

    def test_create_observation(self):

        data = self.create_observation()

        self.assertEqual(data["heart_rate"], 82)
        self.assertEqual(data["oxygen_saturation"], 98)
        self.assertEqual(data["blood_pressure"], "120/80")
        self.assertEqual(data["patient_id"], self.patient_id)

    def test_get_observation_by_id(self):

        data = self.create_observation()

        response = self.client.get(
            f"/observations/{data['id']}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], data["id"])

    def test_observation_history(self):

        self.create_observation(heart_rate=75)
        self.create_observation(heart_rate=85)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["observations"]), 2)

    def test_latest_observation(self):

        now = datetime.now(timezone.utc)

        self.create_observation(
            heart_rate=95,
            recorded_at=now.isoformat(),
        )

        self.create_observation(
            heart_rate=70,
            recorded_at=(
                now - timedelta(hours=2)
            ).isoformat(),
        )

        response = self.client.get(
            f"{self.url}/latest"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["heart_rate"], 95)

    def test_observation_trends(self):

        now = datetime.now(timezone.utc)

        self.create_observation(
            heart_rate=90,
            recorded_at=now.isoformat(),
        )

        self.create_observation(
            heart_rate=70,
            recorded_at=(
                now - timedelta(hours=2)
            ).isoformat(),
        )

        response = self.client.get(
            f"{self.url}/trends"
        )

        self.assertEqual(response.status_code, 200)

        trends = response.json()["trends"]

        self.assertEqual(len(trends), 2)
        self.assertEqual(trends[0]["heart_rate"], 70)
        self.assertEqual(trends[1]["heart_rate"], 90)

    def test_invalid_oxygen_saturation(self):

        self.payload["oxygen_saturation"] = 105

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    def test_negative_heart_rate(self):

        self.payload["heart_rate"] = -10

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_blood_pressure(self):

        self.payload["systolic_bp"] = 70
        self.payload["diastolic_bp"] = 100

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    def test_future_observation(self):

        future = (
            datetime.now(timezone.utc)
            + timedelta(days=1)
        )

        self.payload["recorded_at"] = future.isoformat()

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_consciousness(self):

        self.payload["consciousness"] = "X"

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_patient(self):

        response = self.client.post(
            f"/patients/{uuid4()}/observations",
            json=self.payload,
        )

        self.assertEqual(response.status_code, 404)

    def test_inactive_patient(self):

        self.patient.is_active = False
        self.db.flush()

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 409)

    def test_missing_observation(self):

        response = self.client.get(
            f"/observations/{uuid4()}"
        )

        self.assertEqual(response.status_code, 404)

    def test_empty_history(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 0)
        self.assertEqual(data["observations"], [])

    def test_observation_pagination(self):

        self.create_observation(heart_rate=70)
        self.create_observation(heart_rate=80)
        self.create_observation(heart_rate=90)

        response = self.client.get(
            self.url,
            params={"page": 1, "limit": 2},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 3)
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(len(data["observations"]), 2)
        self.assertTrue(data["has_next"])


if __name__ == "__main__":
    unittest.main()