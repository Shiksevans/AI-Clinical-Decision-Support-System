import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app

from app.models import (
    Patient,
    ClinicalObservation,
    ClinicalAlert,
)


class AlertManagementTests(unittest.TestCase):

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

        # Create a synthetic patient.

        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Synthetic",
            last_name="AlertManagement",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        self.patient_id = self.patient.id

        # Create a synthetic observation.

        self.observation = ClinicalObservation(
            patient_id=self.patient_id,
            heart_rate=112,
            respiratory_rate=25,
            oxygen_saturation=98,
            systolic_bp=120,
            diastolic_bp=80,
            temperature_c=Decimal("36.7"),
            supplemental_oxygen=False,
            consciousness="A",
            notes="Synthetic alert management test",
            recorded_at=datetime.now(timezone.utc),
        )

        self.db.add(self.observation)
        self.db.flush()

        # Create four demonstration alerts.

        self.low = self.create_alert(
            "LOW",
            "TEST_LOW",
        )

        self.moderate = self.create_alert(
            "MODERATE",
            "TEST_MODERATE",
        )

        self.high = self.create_alert(
            "HIGH",
            "TEST_HIGH",
        )

        self.critical = self.create_alert(
            "CRITICAL",
            "TEST_CRITICAL",
        )

        self.high_id = self.high.id

        self.patient_url = (
            f"/patients/{self.patient_id}/alerts"
        )

        self.alert_url = f"/alerts/{self.high_id}"

        self.acknowledge_url = (
            f"{self.alert_url}/acknowledge"
        )

        self.db.commit()

    def create_alert(self, severity, rule_code):

        alert = ClinicalAlert(
            observation_id=self.observation.id,
            rule_code=rule_code,
            rule_version="TEST-1.0",
            category="Synthetic testing",
            severity=severity,
            title=f"{severity} test alert",
            measurement="heart_rate",
            measured_value="112",
            unit="bpm",
            trigger_condition="Synthetic test condition",
            explanation="Automated alert management test.",
            reference_source="Synthetic test fixture",
            status="OPEN",
        )

        self.db.add(alert)
        self.db.flush()

        return alert

    def acknowledge(self):

        return self.client.patch(
            self.acknowledge_url,
            json={
                "acknowledged_by": "TEST_REVIEWER"
            },
        )

    # 1. Retrieve all alerts
    def test_retrieve_all_alerts(self):

        response = self.client.get("/alerts/")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("alerts", data)
        self.assertGreaterEqual(data["total"], 4)

    # 2. Retrieve individual alert
    def test_retrieve_individual_alert(self):

        response = self.client.get(self.alert_url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], str(self.high_id))
        self.assertEqual(data["severity"], "HIGH")

    # 3. Handle missing alert
    def test_missing_alert(self):

        response = self.client.get(
            f"/alerts/{uuid4()}"
        )

        self.assertEqual(response.status_code, 404)

    # 4. Retrieve open alerts
    def test_open_alerts(self):

        response = self.client.get("/alerts/open")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertGreaterEqual(data["total"], 4)

        for alert in data["alerts"]:
            self.assertEqual(alert["status"], "OPEN")

    # 5. Filter high priority alerts
    def test_high_severity_filter(self):

        response = self.client.get(
            "/alerts/open",
            params={"severity": "HIGH"},
        )

        self.assertEqual(response.status_code, 200)

        alerts = response.json()["alerts"]

        self.assertGreaterEqual(len(alerts), 1)

        for alert in alerts:
            self.assertEqual(alert["severity"], "HIGH")

    # 6. Filter moderate alerts
    def test_moderate_severity_filter(self):

        response = self.client.get(
            self.patient_url,
            params={"severity": "MODERATE"},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)

        self.assertEqual(
            data["alerts"][0]["severity"],
            "MODERATE",
        )

    # 7. Retrieve patient-specific alerts
    def test_patient_alerts(self):

        response = self.client.get(self.patient_url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 4)

        for alert in data["alerts"]:

            self.assertEqual(
                alert["patient_id"],
                str(self.patient_id),
            )

    # 8. Reject unknown patient
    def test_unknown_patient(self):

        response = self.client.get(
            f"/patients/{uuid4()}/alerts"
        )

        self.assertEqual(response.status_code, 404)

    # 9. Verify severity priority ordering
    def test_priority_sorting(self):

        response = self.client.get(self.patient_url)

        self.assertEqual(response.status_code, 200)

        alerts = response.json()["alerts"]

        severity_order = [
            alert["severity"]
            for alert in alerts
        ]

        self.assertEqual(
            severity_order,
            [
                "CRITICAL",
                "HIGH",
                "MODERATE",
                "LOW",
            ],
        )

    # 10. Verify alert pagination
    def test_alert_pagination(self):

        response = self.client.get(
            self.patient_url,
            params={
                "page": 1,
                "limit": 2,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 4)
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(len(data["alerts"]), 2)
        self.assertTrue(data["has_next"])
        self.assertFalse(data["has_previous"])

    # 11. Reject invalid page
    def test_invalid_page(self):

        response = self.client.get(
            "/alerts/",
            params={"page": 0},
        )

        self.assertEqual(response.status_code, 422)

    # 12. Reject invalid severity
    def test_invalid_severity(self):

        response = self.client.get(
            "/alerts/",
            params={"severity": "INVALID"},
        )

        self.assertEqual(response.status_code, 422)

    # 13. Verify dashboard summary
    def test_alert_summary(self):

        response = self.client.get(
            "/alerts/summary"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertGreaterEqual(data["total_alerts"], 4)
        self.assertGreaterEqual(data["open_alerts"], 4)

        self.assertGreaterEqual(
            data["critical_alerts"], 1
        )

        self.assertGreaterEqual(
            data["high_alerts"], 1
        )

        self.assertGreaterEqual(
            data["moderate_alerts"], 1
        )

        self.assertGreaterEqual(
            data["low_alerts"], 1
        )

        self.assertGreaterEqual(
            data["patients_with_open_alerts"], 1
        )

        self.assertGreaterEqual(
            data["alerts_last_24_hours"], 4
        )

        self.assertEqual(
            data["total_alerts"],
            data["open_alerts"]
            + data["acknowledged_alerts"],
        )

    # 14. Acknowledge alert successfully
    def test_acknowledge_alert(self):

        response = self.acknowledge()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["status"],
            "ACKNOWLEDGED",
        )

        self.assertTrue(data["is_acknowledged"])

    # 15. Verify reviewer identity
    def test_acknowledgement_reviewer(self):

        response = self.acknowledge()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["acknowledged_by"],
            "TEST_REVIEWER",
        )

    # 16. Verify acknowledgement timestamp
    def test_acknowledgement_timestamp(self):

        response = self.acknowledge()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIsNotNone(
            data["acknowledged_at"]
        )

        created = datetime.fromisoformat(
            data["created_at"]
        )

        acknowledged = datetime.fromisoformat(
            data["acknowledged_at"]
        )

        self.assertGreaterEqual(
            acknowledged,
            created,
        )

    # 17. Prevent duplicate acknowledgement
    def test_duplicate_acknowledgement(self):

        first = self.acknowledge()

        second = self.acknowledge()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    # 18. Reject empty reviewer
    def test_empty_reviewer(self):

        response = self.client.patch(
            self.acknowledge_url,
            json={"acknowledged_by": "   "},
        )

        self.assertEqual(response.status_code, 422)

    # 19. Reject missing alert acknowledgement
    def test_acknowledge_missing_alert(self):

        response = self.client.patch(
            f"/alerts/{uuid4()}/acknowledge",
            json={
                "acknowledged_by": "TEST_REVIEWER"
            },
        )

        self.assertEqual(response.status_code, 404)

    # 20. Verify statistics after acknowledgement
    def test_summary_after_acknowledgement(self):

        before_response = self.client.get(
            "/alerts/summary"
        )

        self.assertEqual(
            before_response.status_code,
            200,
        )

        before = before_response.json()

        result = self.acknowledge()

        self.assertEqual(result.status_code, 200)

        after_response = self.client.get(
            "/alerts/summary"
        )

        self.assertEqual(
            after_response.status_code,
            200,
        )

        after = after_response.json()

        self.assertEqual(
            after["open_alerts"],
            before["open_alerts"] - 1,
        )

        self.assertEqual(
            after["acknowledged_alerts"],
            before["acknowledged_alerts"] + 1,
        )

        self.assertEqual(
            after["high_alerts"],
            before["high_alerts"] - 1,
        )

        self.assertEqual(
            after["total_alerts"],
            before["total_alerts"],
        )


if __name__ == "__main__":
    unittest.main()