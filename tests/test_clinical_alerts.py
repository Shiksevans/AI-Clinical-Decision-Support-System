import unittest

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal

from app.models import (
    Patient,
    ClinicalObservation,
    ClinicalAlert,
)


class ClinicalAlertTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        # Create a synthetic patient
        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Test",
            last_name="Alert",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        # Create a synthetic observation
        self.observation = ClinicalObservation(
            patient_id=self.patient.id,
            heart_rate=110,
            respiratory_rate=22,
            oxygen_saturation=95,
            systolic_bp=120,
            diastolic_bp=80,
            temperature_c=Decimal("37.5"),
            supplemental_oxygen=False,
            consciousness="A",
            notes="Synthetic alert model test",
            recorded_at=datetime.now(timezone.utc),
        )

        self.db.add(self.observation)
        self.db.flush()

    def create_alert(self, **overrides):

        data = {
            "observation_id": self.observation.id,
            "rule_code": "TEST_HR_001",
            "rule_version": "1.0",
            "category": "Vital Signs",
            "severity": "MODERATE",
            "title": "Synthetic heart rate alert",
            "measurement": "heart_rate",
            "measured_value": "110",
            "unit": "bpm",
            "trigger_condition": "Synthetic test condition",
            "explanation": (
                "Measurement matched a synthetic "
                "database testing rule."
            ),
            "reference_source": "Internal test fixture",
        }

        data.update(overrides)

        alert = ClinicalAlert(**data)

        self.db.add(alert)
        self.db.flush()

        return alert

    def assert_constraint_violation(self, **overrides):

        with self.assertRaises(IntegrityError) as error:
            self.create_alert(**overrides)

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23514",
        )

    # 1. Create alert successfully
    def test_alert_creation(self):

        alert = self.create_alert()

        self.db.refresh(alert)

        self.assertEqual(
            alert.title,
            "Synthetic heart rate alert",
        )

        self.assertEqual(alert.severity, "MODERATE")

    # 2. Verify UUID generation
    def test_alert_uuid(self):

        alert = self.create_alert()

        self.assertIsInstance(alert.id, UUID)

    # 3. Verify observation relationship
    def test_observation_relationship(self):

        alert = self.create_alert()

        self.assertEqual(
            alert.observation_id,
            self.observation.id,
        )

    # 4. Verify default alert status
    def test_default_open_status(self):

        alert = self.create_alert()

        self.assertEqual(alert.status, "OPEN")
        self.assertFalse(alert.is_acknowledged)

    # 5. Verify automatic timestamp
    def test_creation_timestamp(self):

        alert = self.create_alert()

        self.assertIsNotNone(alert.created_at)

    # 6. Reject invalid severity
    def test_invalid_severity(self):

        self.assert_constraint_violation(
            severity="INVALID"
        )

    # 7. Reject invalid status
    def test_invalid_status(self):

        self.assert_constraint_violation(
            status="INVALID"
        )

    # 8. Prevent duplicate alerts
    def test_duplicate_alert(self):

        self.create_alert()

        with self.assertRaises(IntegrityError) as error:
            self.create_alert()

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23505",
        )

    # 9. Allow different rule versions
    def test_different_rule_versions(self):

        first = self.create_alert(
            rule_version="1.0"
        )

        second = self.create_alert(
            rule_version="2.0"
        )

        self.assertNotEqual(first.id, second.id)

        self.assertNotEqual(
            first.rule_version,
            second.rule_version,
        )

    # 10. Allow multiple independent rules
    def test_multiple_rules(self):

        first = self.create_alert(
            rule_code="TEST_RULE_001"
        )

        second = self.create_alert(
            rule_code="TEST_RULE_002"
        )

        self.assertNotEqual(first.id, second.id)

    # 11. Reject empty rule code
    def test_empty_rule_code(self):

        self.assert_constraint_violation(
            rule_code="   "
        )

    # 12. Reject empty rule version
    def test_empty_rule_version(self):

        self.assert_constraint_violation(
            rule_version=""
        )

    # 13. Reject empty title
    def test_empty_title(self):

        self.assert_constraint_violation(
            title=""
        )

    # 14. Require an explanation
    def test_empty_explanation(self):

        self.assert_constraint_violation(
            explanation="   "
        )

    # 15. Require a triggering condition
    def test_empty_trigger_condition(self):

        self.assert_constraint_violation(
            trigger_condition=""
        )

    # 16. Require a reference source
    def test_empty_reference_source(self):

        self.assert_constraint_violation(
            reference_source=""
        )

    # 17. Acknowledge an alert successfully
    def test_successful_acknowledgement(self):

        alert = self.create_alert()

        alert.status = "ACKNOWLEDGED"

        alert.acknowledged_at = (
            alert.created_at + timedelta(seconds=1)
        )

        alert.acknowledged_by = "TEST_REVIEWER_001"

        self.db.flush()
        self.db.refresh(alert)

        self.assertTrue(alert.is_acknowledged)

        self.assertEqual(
            alert.acknowledged_by,
            "TEST_REVIEWER_001",
        )

    # 18. Reject incomplete acknowledgement
    def test_missing_acknowledgement_details(self):

        self.assert_constraint_violation(
            status="ACKNOWLEDGED",
            acknowledged_at=None,
            acknowledged_by=None,
        )

    # 19. Reject acknowledgement before creation
    def test_invalid_acknowledgement_time(self):

        self.assert_constraint_violation(
            status="ACKNOWLEDGED",
            acknowledged_at=(
                datetime.now(timezone.utc)
                - timedelta(days=1)
            ),
            acknowledged_by="TEST_REVIEWER_001",
        )

    # 20. Reject nonexistent observation
    def test_nonexistent_observation(self):

        with self.assertRaises(IntegrityError) as error:
            self.create_alert(
                observation_id=uuid4()
            )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23503",
        )


if __name__ == "__main__":
    unittest.main()