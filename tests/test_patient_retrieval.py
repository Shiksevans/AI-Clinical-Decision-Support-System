import unittest
from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient


class PatientRetrievalTests(unittest.TestCase):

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

        # Unique surname for isolated search tests
        self.surname = f"Demo{uuid4().hex[:10]}"

        self.patient_one = self.create_patient(
            first_name="Alice",
            is_active=True,
        )

        self.patient_two = self.create_patient(
            first_name="Brian",
            is_active=False,
        )

        self.patient_three = self.create_patient(
            first_name="Clara",
            is_active=True,
        )

    def create_patient(self, first_name, is_active):

        patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name=first_name,
            last_name=self.surname,
            date_of_birth=date(1995, 5, 15),
            sex="Unknown",
            blood_group="O+",
            is_active=is_active,
        )

        self.db.add(patient)
        self.db.flush()

        return patient

    # 1. Retrieve all patients
    def test_retrieve_patients(self):

        response = self.client.get("/patients/")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("patients", data)
        self.assertIn("total", data)
        self.assertGreaterEqual(data["total"], 3)

    # 2. Retrieve an individual patient
    def test_retrieve_patient_by_id(self):

        patient_id = self.patient_one.id

        response = self.client.get(
            f"/patients/{patient_id}"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], str(patient_id))
        self.assertEqual(data["first_name"], "Alice")

    # 3. Handle missing patients
    def test_patient_not_found(self):

        response = self.client.get(
            f"/patients/{uuid4()}"
        )

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Patient not found.",
        )

    # 4. Search using surname
    def test_search_by_surname(self):

        response = self.client.get(
            "/patients/search",
            params={"q": self.surname},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 3)

    # 5. Case-insensitive search
    def test_case_insensitive_search(self):

        response = self.client.get(
            "/patients/search",
            params={"q": self.surname.upper()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 3)

    # 6. Search medical record number
    def test_search_by_medical_record_number(self):

        mrn = self.patient_one.medical_record_number

        response = self.client.get(
            "/patients/search",
            params={"q": mrn},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)

        self.assertEqual(
            data["patients"][0]["medical_record_number"],
            mrn,
        )

    # 7. Filter active patients
    def test_filter_active_patients(self):

        response = self.client.get(
            "/patients/search",
            params={
                "q": self.surname,
                "is_active": True,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 2)

        for patient in data["patients"]:
            self.assertTrue(patient["is_active"])

    # 8. Filter inactive patients
    def test_filter_inactive_patients(self):

        response = self.client.get(
            "/patients/search",
            params={
                "q": self.surname,
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertFalse(data["patients"][0]["is_active"])

    # 9. Verify pagination
    def test_pagination(self):

        response = self.client.get(
            "/patients/search",
            params={
                "q": self.surname,
                "page": 1,
                "limit": 2,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 3)
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(len(data["patients"]), 2)

        self.assertTrue(data["has_next"])
        self.assertFalse(data["has_previous"])

        second_page = self.client.get(
            "/patients/search",
            params={
                "q": self.surname,
                "page": 2,
                "limit": 2,
            },
        )

        self.assertEqual(second_page.status_code, 200)

        second_data = second_page.json()

        self.assertEqual(len(second_data["patients"]), 1)
        self.assertFalse(second_data["has_next"])
        self.assertTrue(second_data["has_previous"])

        first_ids = {
            patient["id"]
            for patient in data["patients"]
        }

        self.assertNotIn(
            second_data["patients"][0]["id"],
            first_ids,
        )

    # 10. Reject invalid page numbers
    def test_invalid_page_number(self):

        response = self.client.get(
            "/patients/",
            params={"page": 0},
        )

        self.assertEqual(response.status_code, 422)

    # 11. Reject excessive page sizes
    def test_invalid_page_limit(self):

        response = self.client.get(
            "/patients/",
            params={"limit": 101},
        )

        self.assertEqual(response.status_code, 422)

    # 12. Search with no matching records
    def test_search_no_results(self):

        response = self.client.get(
            "/patients/search",
            params={"q": uuid4().hex},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 0)
        self.assertEqual(data["patients"], [])
        self.assertEqual(data["total_pages"], 0)


if __name__ == "__main__":
    unittest.main()