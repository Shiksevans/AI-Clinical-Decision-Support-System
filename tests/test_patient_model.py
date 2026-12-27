import unittest
import uuid
from datetime import date

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Patient


class PatientModelTests(unittest.TestCase):

    def setUp(self):
        self.db = SessionLocal()
        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

    def create_patient(self, **overrides):
        data = {
            "medical_record_number": (
                f"TEST-{uuid.uuid4().hex[:16]}"
            ),
            "first_name": "Test",
            "last_name": "Patient",
            "date_of_birth": date(1995, 6, 15),
            "sex": "Male",
            "blood_group": "O+",
            "allergies": None,
            "medical_history": None,
        }

        data.update(overrides)

        patient = Patient(**data)

        self.db.add(patient)
        self.db.flush()

        return patient

    def test_patient_creation(self):
        patient = self.create_patient()

        self.db.refresh(patient)

        self.assertEqual(patient.first_name, "Test")
        self.assertEqual(patient.last_name, "Patient")
        self.assertEqual(patient.blood_group, "O+")

    def test_automatic_uuid(self):
        patient = self.create_patient()

        self.assertIsInstance(patient.id, uuid.UUID)

    def test_full_name(self):
        patient = self.create_patient()

        self.assertEqual(
            patient.full_name,
            "Test Patient",
        )

    def test_age_calculation(self):
        patient = self.create_patient(
            date_of_birth=date(2000, 1, 1)
        )

        expected_age = date.today().year - 2000

        self.assertEqual(patient.age, expected_age)

    def test_duplicate_medical_record_number(self):
        patient = self.create_patient()

        with self.assertRaises(IntegrityError) as error:
            self.create_patient(
                medical_record_number=(
                    patient.medical_record_number
                )
            )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23505",
        )

    def test_invalid_blood_group(self):
        with self.assertRaises(IntegrityError) as error:
            self.create_patient(blood_group="XYZ")

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23514",
        )

    def test_automatic_timestamps(self):
        patient = self.create_patient()

        self.assertIsNotNone(patient.created_at)
        self.assertIsNotNone(patient.updated_at)

    def test_default_active_status(self):
        patient = self.create_patient()

        self.assertTrue(patient.is_active)


if __name__ == "__main__":
    unittest.main()