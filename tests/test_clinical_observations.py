import unittest

from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Patient, ClinicalObservation


class ClinicalObservationTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Test",
            last_name="Observation",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

    def create_observation(self, **overrides):

        data = {
            "patient_id": self.patient.id,
            "heart_rate": 82,
            "respiratory_rate": 18,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "temperature_c": Decimal("36.7"),
            "supplemental_oxygen": False,
            "consciousness": "A",
            "notes": "Synthetic test observation",
            "recorded_at": datetime.now(timezone.utc),
        }

        data.update(overrides)

        observation = ClinicalObservation(**data)

        self.db.add(observation)
        self.db.flush()

        return observation

    def assert_constraint_violation(self, **overrides):

        with self.assertRaises(IntegrityError) as error:
            self.create_observation(**overrides)

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23514",
        )

    # 1. Create a clinical observation
    def test_observation_creation(self):

        observation = self.create_observation()

        self.db.refresh(observation)

        self.assertEqual(observation.heart_rate, 82)
        self.assertEqual(observation.respiratory_rate, 18)
        self.assertEqual(observation.oxygen_saturation, 98)

    # 2. Verify UUID generation
    def test_observation_uuid(self):

        observation = self.create_observation()

        self.assertIsInstance(observation.id, UUID)

    # 3. Verify patient relationship
    def test_patient_relationship(self):

        observation = self.create_observation()

        self.assertEqual(
            observation.patient_id,
            self.patient.id,
        )

    # 4. Verify blood pressure formatting
    def test_blood_pressure_format(self):

        observation = self.create_observation()

        self.assertEqual(
            observation.blood_pressure,
            "120/80",
        )

    # 5. Verify temperature precision
    def test_temperature_precision(self):

        observation = self.create_observation(
            temperature_c=Decimal("37.4")
        )

        self.db.refresh(observation)

        self.assertEqual(
            observation.temperature_c,
            Decimal("37.4"),
        )

    # 6. Verify automatic timestamps
    def test_creation_timestamp(self):

        observation = self.create_observation()

        self.assertIsNotNone(observation.created_at)
        self.assertIsNotNone(observation.recorded_at)

    # 7. Reject negative heart rate
    def test_negative_heart_rate(self):

        self.assert_constraint_violation(
            heart_rate=-10
        )

    # 8. Reject negative respiratory rate
    def test_negative_respiratory_rate(self):

        self.assert_constraint_violation(
            respiratory_rate=-5
        )

    # 9. Reject oxygen saturation above 100
    def test_excessive_oxygen_saturation(self):

        self.assert_constraint_violation(
            oxygen_saturation=110
        )

    # 10. Reject negative oxygen saturation
    def test_negative_oxygen_saturation(self):

        self.assert_constraint_violation(
            oxygen_saturation=-1
        )

    # 11. Reject inconsistent blood pressure
    def test_invalid_blood_pressure(self):

        self.assert_constraint_violation(
            systolic_bp=70,
            diastolic_bp=100,
        )

    # 12. Reject invalid consciousness values
    def test_invalid_consciousness(self):

        self.assert_constraint_violation(
            consciousness="X"
        )

    # 13. Reject invalid temperature
    def test_invalid_temperature(self):

        self.assert_constraint_violation(
            temperature_c=Decimal("-5.0")
        )

    # 14. Reject nonexistent patient references
    def test_nonexistent_patient(self):

        with self.assertRaises(IntegrityError) as error:
            self.create_observation(
                patient_id=uuid4()
            )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23503",
        )

    # 15. Preserve observation history
    def test_multiple_observations(self):

        now = datetime.now(timezone.utc)

        first = self.create_observation(
            heart_rate=75,
            recorded_at=now - timedelta(hours=1),
        )

        second = self.create_observation(
            heart_rate=95,
            recorded_at=now,
        )

        self.assertNotEqual(first.id, second.id)

        statement = (
            select(ClinicalObservation)
            .where(
                ClinicalObservation.patient_id
                == self.patient.id
            )
            .order_by(
                ClinicalObservation.recorded_at.asc()
            )
        )

        observations = self.db.scalars(statement).all()

        self.assertEqual(len(observations), 2)
        self.assertEqual(observations[0].heart_rate, 75)
        self.assertEqual(observations[1].heart_rate, 95)


if __name__ == "__main__":
    unittest.main()