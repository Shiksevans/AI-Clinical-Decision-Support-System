import unittest
from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Patient


class PatientSortingTests(unittest.TestCase):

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

        for name in ["Clara", "Alice", "Brian"]:
            patient = Patient(
                medical_record_number=(
                    f"MRN-{uuid4().hex[:16].upper()}"
                ),
                first_name=name,
                last_name="SortingTest",
                date_of_birth=date(1995, 1, 1),
                sex="Unknown",
                blood_group="O+",
                is_active=True,
            )

            self.db.add(patient)

        self.db.flush()

    def verify_sorting(self, column_name, order):
        response = self.client.get(
            "/patients/",
            params={
                "sort_by": column_name,
                "order": order,
                "limit": 100,
            },
        )

        self.assertEqual(response.status_code, 200)

        patients = response.json()["patients"]

        self.assertGreaterEqual(len(patients), 3)

        column = getattr(Patient, column_name)

        sorting = (
            column.asc()
            if order == "asc"
            else column.desc()
        )

        expected_ids = self.db.scalars(
            select(Patient.id)
            .order_by(sorting, Patient.id.asc())
            .limit(100)
        ).all()

        actual_ids = [
            patient["id"]
            for patient in patients
        ]

        self.assertEqual(
            actual_ids,
            [str(value) for value in expected_ids],
        )

    def test_first_name_ascending(self):
        self.verify_sorting("first_name", "asc")

    def test_first_name_descending(self):
        self.verify_sorting("first_name", "desc")

    def test_registration_date_sorting(self):
        self.verify_sorting("created_at", "desc")

    def test_invalid_sorting_column(self):
        response = self.client.get(
            "/patients/",
            params={"sort_by": "invalid_column"},
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_sorting_order(self):
        response = self.client.get(
            "/patients/",
            params={"order": "invalid_order"},
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()