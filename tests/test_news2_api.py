import unittest

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app

from app.models import (
    Patient,
    ClinicalObservation,
    NEWS2Assessment,
)


class NEWS2APITests(unittest.TestCase):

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
            first_name="Synthetic",
            last_name="NEWS2",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        self.patient_id = self.patient.id

        self.db.commit()

        self.observation_url = (
            f"/patients/{self.patient_id}/observations"
        )

        self.news2_url = (
            f"/patients/{self.patient_id}/news2"
        )

        self.payload = {
            "heart_rate": 112,
            "respiratory_rate": 25,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "temperature_c": 36.7,
            "supplemental_oxygen": False,
            "consciousness": "A",
            "eligible_adult_demo": True,
            "setting": "General ward",
            "postpartum": False,
            "calculate_news2": True,
            "pregnant": False,
            "oxygen_scale": 1,
            "scale2_confirmed": False,
            "notes": "Synthetic NEWS2 API test",
        }

    def create_observation(self, **overrides):

        payload = self.payload.copy()
        payload.update(overrides)

        response = self.client.post(
            self.observation_url,
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        return response.json()

    def get_latest(self):

        response = self.client.get(
            f"{self.news2_url}/latest"
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        return response.json()

    # 1. Automatic assessment generation
    def test_automatic_assessment(self):

        observation = self.create_observation()

        assessment = self.db.scalar(
            select(NEWS2Assessment).where(
                NEWS2Assessment.observation_id
                == UUID(observation["id"])
            )
        )

        self.assertIsNotNone(assessment)
        self.assertEqual(assessment.total_score, 5)

    # 2. Retrieve the latest assessment
    def test_latest_assessment(self):

        observation = self.create_observation()

        data = self.get_latest()

        self.assertEqual(
            data["observation_id"],
            observation["id"],
        )

        self.assertEqual(data["total_score"], 5)

    # 3. Individual component breakdown
    def test_component_breakdown(self):

        self.create_observation()

        data = self.get_latest()

        components = data["component_scores"]

        self.assertEqual(len(components), 7)
        self.assertEqual(components["heart_rate"], 2)
        self.assertEqual(components["respiratory_rate"], 3)

        self.assertEqual(
            sum(components.values()),
            data["total_score"],
        )

    # 4. Three-point component detection
    def test_three_point_detection(self):

        self.create_observation()

        data = self.get_latest()

        self.assertTrue(
            data["has_three_point_component"]
        )

        self.assertIn(
            "respiratory_rate",
            data["three_point_fields"],
        )

    # 5. Zero aggregate score
    def test_zero_score(self):

        self.create_observation(
            heart_rate=82,
            respiratory_rate=18,
        )

        data = self.get_latest()

        self.assertEqual(data["total_score"], 0)

        self.assertFalse(
            data["has_three_point_component"]
        )

    # 6. Assessment history
    def test_assessment_history(self):

        self.create_observation()

        self.create_observation(
            heart_rate=82,
            respiratory_rate=18,
        )

        response = self.client.get(
            f"{self.news2_url}/history"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["returned_count"], 2)
        self.assertEqual(len(data["assessments"]), 2)

    # 7. Chronological trends
    def test_assessment_trends(self):

        now = datetime.now(timezone.utc)

        self.create_observation(
            recorded_at=now.isoformat(),
        )

        self.create_observation(
            heart_rate=82,
            respiratory_rate=18,
            recorded_at=(
                now - timedelta(hours=2)
            ).isoformat(),
        )

        response = self.client.get(
            f"{self.news2_url}/trends"
        )

        self.assertEqual(response.status_code, 200)

        trends = response.json()["trends"]

        self.assertEqual(len(trends), 2)

        self.assertEqual(
            trends[0]["total_score"],
            0,
        )

        self.assertEqual(
            trends[1]["total_score"],
            5,
        )

    # 8. Observation-specific assessment
    def test_assessment_by_observation(self):

        observation = self.create_observation()

        response = self.client.get(
            f"/observations/{observation['id']}/news2"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total_score"], 5)

        self.assertEqual(
            data["observation_id"],
            observation["id"],
        )

    # 9. Missing patient
    def test_missing_patient(self):

        response = self.client.get(
            f"/patients/{uuid4()}/news2/latest"
        )

        self.assertEqual(response.status_code, 404)

    # 10. Missing assessment
    def test_missing_assessment(self):

        response = self.client.get(
            f"{self.news2_url}/latest"
        )

        self.assertEqual(response.status_code, 404)

    # 11. Empty assessment history
    def test_empty_history(self):

        response = self.client.get(
            f"{self.news2_url}/history"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["returned_count"], 0)
        self.assertEqual(data["assessments"], [])

    # 12. Disabled assessment calculation
    def test_disabled_assessment(self):

        observation = self.create_observation(
            calculate_news2=False,
        )

        response = self.client.get(
            f"/observations/{observation['id']}/news2"
        )

        self.assertEqual(response.status_code, 404)

    # 13. Reject missing oxygen scale
    def test_missing_oxygen_scale(self):

        self.payload["oxygen_scale"] = None

        response = self.client.post(
            self.observation_url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 14. Reject unconfirmed Scale 2
    def test_unconfirmed_scale_two(self):

        self.payload["oxygen_scale"] = 2
        self.payload["scale2_confirmed"] = False

        response = self.client.post(
            self.observation_url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 15. Reject unsupported pregnancy status
    def test_pregnancy_exclusion(self):

        self.payload["pregnant"] = True

        response = self.client.post(
            self.observation_url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 16. Reject missing eligibility confirmation
    def test_missing_eligibility(self):

        self.payload["eligible_adult_demo"] = False

        response = self.client.post(
            self.observation_url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 17. Verify patient record isolation
    def test_patient_isolation(self):

        self.create_observation()

        another_patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Second",
            last_name="Synthetic",
            date_of_birth=date(1985, 1, 1),
            sex="Female",
            is_active=True,
        )

        self.db.add(another_patient)
        self.db.flush()

        response = self.client.get(
            f"/patients/{another_patient.id}/news2/history"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["returned_count"],
            0,
        )

    # 18. Verify transaction rollback
    def test_assessment_failure_rollback(self):

        with patch(
            "app.services.observation."
            "create_news2_assessment",
            side_effect=RuntimeError(
                "Simulated NEWS2 failure"
            ),
        ):

            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated NEWS2 failure",
            ):

                self.client.post(
                    self.observation_url,
                    json=self.payload,
                )

        observation_count = self.db.scalar(
            select(func.count())
            .select_from(ClinicalObservation)
            .where(
                ClinicalObservation.patient_id
                == self.patient_id
            )
        )

        self.assertEqual(observation_count, 0)


if __name__ == "__main__":
    unittest.main()
