import unittest
from datetime import date, timedelta
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient


class PatientAPITests(unittest.TestCase):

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
            app.dependency_overrides.update(original_overrides)

        self.addCleanup(restore_overrides)
        app.dependency_overrides[get_db] = override_get_db

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.patient_data = {
            "first_name": "Test",
            "last_name": "Kamau",
            "date_of_birth": "1990-05-15",
            "sex": "Male",
            "blood_group": "O+",
            "allergies": "Penicillin",
            "medical_history": "History of hypertension",
        }

    def test_successful_registration(self):
        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.assertEqual(data["full_name"], "Test Kamau")
        self.assertTrue(data["is_active"])
        self.assertIn("id", data)
        self.assertIn("created_at", data)

    def test_medical_record_number_generation(self):
        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.assertRegex(
            data["medical_record_number"],
            r"^MRN-[0-9A-F]{16}$",
        )

    def test_patient_saved_to_database(self):
        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 201)

        patient_id = UUID(response.json()["id"])

        self.db.expire_all()

        patient = self.db.get(Patient, patient_id)

        self.assertIsNotNone(patient)
        self.assertEqual(patient.first_name, "Test")
        self.assertEqual(patient.last_name, "Kamau")

    def test_missing_first_name(self):
        del self.patient_data["first_name"]

        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 422)

    def test_future_date_of_birth(self):
        tomorrow = date.today() + timedelta(days=1)

        self.patient_data["date_of_birth"] = (
            tomorrow.isoformat()
        )

        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_blood_group(self):
        self.patient_data["blood_group"] = "XYZ"

        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_phone_number(self):
        self.patient_data["phone_number"] = "INVALID"

        response = self.client.post(
            "/patients/",
            json=self.patient_data,
        )

        self.assertEqual(response.status_code, 422)

    def test_duplicate_medical_record_conflict(self):
        with patch(
            "app.services.patient.generate_medical_record_number",
            return_value="MRN-ABCDEF1234567890",
        ):
            first = self.client.post(
                "/patients/",
                json=self.patient_data,
            )

            second = self.client.post(
                "/patients/",
                json=self.patient_data,
            )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)


if __name__ == "__main__":
    unittest.main()