import unittest

from datetime import date
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app

from app.models import (
    Patient,
    ClinicalObservation,
    ClinicalAlert,
)

from app.services.alert_engine import (
    generate_observation_alerts,
    get_observation_alerts,
)


class AlertIntegrationTests(unittest.TestCase):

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

        original_overrides = (
            app.dependency_overrides.copy()
        )

        def restore_overrides():
            app.dependency_overrides.clear()
            app.dependency_overrides.update(
                original_overrides
            )

        self.addCleanup(restore_overrides)

        app.dependency_overrides[get_db] = (
            override_get_db
        )

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Synthetic",
            last_name="Integration",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        self.patient_id = self.patient.id

        self.url = (
            f"/patients/{self.patient_id}/observations"
        )

        # Release the setup savepoint.
        # The outer test transaction remains active.
        self.db.commit()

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
            "pregnant": False,
            "notes": "Synthetic integration test",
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

        return UUID(response.json()["id"])

    def count_observations(self):

        statement = (
            select(func.count())
            .select_from(ClinicalObservation)
            .where(
                ClinicalObservation.patient_id
                == self.patient_id
            )
        )

        return self.db.scalar(statement)

    # 1. Verify automatic alert generation
    def test_automatic_alert_generation(self):

        observation_id = self.create_observation()

        alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        self.assertEqual(len(alerts), 2)

        codes = {
            alert.rule_code
            for alert in alerts
        }

        self.assertEqual(
            codes,
            {
                "DEMO_HEART_RATE",
                "DEMO_RESPIRATORY_RATE",
            },
        )

    # 2. Verify no matching component flags
    def test_no_matching_alerts(self):

        observation_id = self.create_observation(
            heart_rate=82,
            respiratory_rate=18,
        )

        alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        self.assertEqual(len(alerts), 0)

    # 3. Verify severity assignment
    def test_alert_severity(self):

        observation_id = self.create_observation()

        alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        severity_map = {
            alert.measurement: alert.severity
            for alert in alerts
        }

        self.assertEqual(
            severity_map["heart_rate"],
            "MODERATE",
        )

        self.assertEqual(
            severity_map["respiratory_rate"],
            "HIGH",
        )

    # 4. Verify explanations and references
    def test_alert_explanations(self):

        observation_id = self.create_observation()

        alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        self.assertEqual(len(alerts), 2)

        for alert in alerts:

            self.assertTrue(alert.explanation)
            self.assertTrue(alert.reference_source)
            self.assertTrue(alert.trigger_condition)
            self.assertTrue(alert.rule_version)

            self.assertIn(
                alert.measured_value,
                alert.explanation,
            )

            self.assertEqual(alert.status, "OPEN")

    # 5. Verify duplicate prevention
    def test_duplicate_alert_prevention(self):

        observation_id = self.create_observation()

        observation = self.db.get(
            ClinicalObservation,
            observation_id,
        )

        patient = self.db.get(
            Patient,
            self.patient_id,
        )

        new_alerts = generate_observation_alerts(
            db=self.db,
            observation=observation,
            patient=patient,
            eligible_adult=True,
        )

        self.assertEqual(len(new_alerts), 0)

        existing_alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        self.assertEqual(len(existing_alerts), 2)

    # 6. Verify disabled evaluation
    def test_disabled_demo_evaluation(self):

        observation_id = self.create_observation(
            eligible_adult_demo=False,
        )

        alerts = get_observation_alerts(
            self.db,
            observation_id,
        )

        self.assertEqual(len(alerts), 0)
        self.assertEqual(self.count_observations(), 1)

    # 7. Reject ineligible age
    def test_underage_demo_rejection(self):

        patient = self.db.get(
            Patient,
            self.patient_id,
        )

        patient.date_of_birth = date(
            date.today().year - 10,
            1,
            1,
        )

        self.db.commit()

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.count_observations(), 0)

    # 8. Verify transaction rollback
    def test_alert_generation_rollback(self):

        before = self.count_observations()

        def simulate_failure(**kwargs):

            generate_observation_alerts(**kwargs)

            raise RuntimeError(
                "Simulated alert generation failure"
            )

        with patch(
            "app.services.observation."
            "generate_observation_alerts",
            side_effect=simulate_failure,
        ):

            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated alert generation failure",
            ):
                self.client.post(
                    self.url,
                    json=self.payload,
                )

        after = self.count_observations()

        self.assertEqual(before, after)

        alert_count = self.db.scalar(
            select(func.count())
            .select_from(ClinicalAlert)
            .join(
                ClinicalObservation,
                ClinicalAlert.observation_id
                == ClinicalObservation.id,
            )
            .where(
                ClinicalObservation.patient_id
                == self.patient_id
            )
        )

        self.assertEqual(alert_count, 0)


if __name__ == "__main__":
    unittest.main()
