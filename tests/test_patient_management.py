import unittest
from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient


class PatientManagementTests(unittest.TestCase):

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
            first_name="Test",
            last_name="Kamau",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            allergies="Penicillin",
            medical_history="Hypertension",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        self.patient_id = str(self.patient.id)

        self.url = f"/patients/{self.patient_id}"

    # 1. Update first name
    def test_update_first_name(self):

        response = self.client.patch(
            self.url,
            json={"first_name": "David"},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["first_name"], "David")
        self.assertEqual(data["full_name"], "David Kamau")

    # 2. Update multiple fields
    def test_update_multiple_fields(self):

        response = self.client.patch(
            self.url,
            json={
                "first_name": "James",
                "last_name": "Mwangi",
                "blood_group": "A+",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["first_name"], "James")
        self.assertEqual(data["last_name"], "Mwangi")
        self.assertEqual(data["blood_group"], "A+")

    # 3. Preserve unchanged information
    def test_partial_update_preserves_fields(self):

        response = self.client.patch(
            self.url,
            json={"first_name": "Peter"},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["last_name"], "Kamau")
        self.assertEqual(data["blood_group"], "O+")
        self.assertEqual(data["allergies"], "Penicillin")

    # 4. Reject empty update
    def test_empty_update(self):

        response = self.client.patch(
            self.url,
            json={},
        )

        self.assertEqual(response.status_code, 422)

    # 5. Reject future date of birth
    def test_future_date_of_birth(self):

        tomorrow = date.today() + timedelta(days=1)

        response = self.client.patch(
            self.url,
            json={
                "date_of_birth": tomorrow.isoformat()
            },
        )

        self.assertEqual(response.status_code, 422)

    # 6. Reject invalid blood group
    def test_invalid_blood_group(self):

        response = self.client.patch(
            self.url,
            json={"blood_group": "XYZ"},
        )

        self.assertEqual(response.status_code, 422)

    # 7. Protect medical record number
    def test_protected_medical_record_number(self):

        response = self.client.patch(
            self.url,
            json={
                "medical_record_number": "MRN-INVALID"
            },
        )

        self.assertEqual(response.status_code, 422)

    # 8. Protect active status
    def test_protected_active_status(self):

        response = self.client.patch(
            self.url,
            json={"is_active": False},
        )

        self.assertEqual(response.status_code, 422)

    # 9. Handle nonexistent patient
    def test_patient_not_found(self):

        response = self.client.patch(
            f"/patients/{uuid4()}",
            json={"first_name": "Unknown"},
        )

        self.assertEqual(response.status_code, 404)

    # 10. Deactivate patient
    def test_deactivate_patient(self):

        response = self.client.patch(
            f"{self.url}/deactivate"
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_active"])

    # 11. Reject repeated deactivation
    def test_duplicate_deactivation(self):

        first = self.client.patch(
            f"{self.url}/deactivate"
        )

        second = self.client.patch(
            f"{self.url}/deactivate"
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    # 12. Reactivate patient
    def test_reactivate_patient(self):

        first = self.client.patch(
            f"{self.url}/deactivate"
        )

        self.assertEqual(first.status_code, 200)

        response = self.client.patch(
            f"{self.url}/reactivate"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_active"])

    # 13. Reject repeated activation
    def test_duplicate_reactivation(self):

        response = self.client.patch(
            f"{self.url}/reactivate"
        )

        self.assertEqual(response.status_code, 409)

    # 14. Prevent editing inactive records
    def test_edit_inactive_patient(self):

        first = self.client.patch(
            f"{self.url}/deactivate"
        )

        self.assertEqual(first.status_code, 200)

        response = self.client.patch(
            self.url,
            json={"first_name": "Changed"},
        )

        self.assertEqual(response.status_code, 409)

    # 15. Preserve deactivated records
    def test_deactivation_preserves_record(self):

        first = self.client.patch(
            f"{self.url}/deactivate"
        )

        self.assertEqual(first.status_code, 200)

        self.db.expire_all()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], self.patient_id)
        self.assertEqual(data["first_name"], "Test")
        self.assertEqual(data["last_name"], "Kamau")
        self.assertFalse(data["is_active"])


if __name__ == "__main__":
    unittest.main()