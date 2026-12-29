
"""Transactional maternity API integration tests."""

import unittest

from datetime import date, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.main import app
from app.database import engine, get_db

from app.models import (
    Patient,
    PregnancyEpisode,
    PregnancyFetus,
)


class MaternityApiTests(unittest.TestCase):

    def setUp(self):

        connection = self.enterContext(
            engine.connect()
        )

        transaction = connection.begin()

        self.addCleanup(
            lambda: transaction.rollback()
            if transaction.is_active else None
        )

        self.db = self.enterContext(
            Session(
                bind=connection,
                join_transaction_mode="create_savepoint",
            )
        )

        self.enterContext(
            patch.dict(
                app.dependency_overrides,
                {get_db: lambda: self.db},
            )
        )

        self.client = self.enterContext(
            TestClient(app)
        )

        self.pid = self.patient()

        self.url = f"/patients/{self.pid}/pregnancies"

        self.payload = {
            "simulation_only": True,
            "recorded_by": "Synthetic maternity reviewer",
        }

        self.twins = [
            {
                "fetus_number": 1,
                "identifier_label": "Baby A",
            },
            {
                "fetus_number": 2,
                "identifier_label": "Baby B",
            },
        ]

    def patient(self, active=True):

        patient = Patient(
            medical_record_number=(
                "MRN-" + uuid4().hex[:16].upper()
            ),
            first_name="Synthetic",
            last_name="Maternity",
            date_of_birth=date(1990, 5, 15),
            sex="Female",
            blood_group="O+",
            is_active=active,
        )

        self.db.add(patient)
        self.db.flush()

        pid = patient.id

        self.db.commit()

        return pid

    def post(self, **changes):

        return self.client.post(
            self.url,
            json=self.payload | changes,
        )

    def create(self, **changes):

        response = self.post(**changes)

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        return response.json()

    def reject(self, **changes):

        result = self.post(**changes)

        self.assertEqual(
            result.status_code,
            422,
            result.text,
        )

    def test_01_active_registration(self):

        row = self.create()

        self.assertEqual(row["status"], "active")

    def test_02_unknown_fetal_count(self):

        row = self.create()

        self.assertIsNone(row["fetal_count"])
        self.assertEqual(row["identity_status"], "unknown")

    def test_03_singleton(self):

        row = self.create(
            fetal_count=1,
            fetuses=self.twins[:1],
        )

        self.assertEqual(row["registered_fetal_count"], 1)
        self.assertEqual(row["identity_status"], "complete")

    def test_04_twins(self):

        row = self.create(
            fetal_count=2,
            fetuses=self.twins,
        )

        self.assertEqual(len(row["fetuses"]), 2)

        self.assertNotEqual(
            row["fetuses"][0]["id"],
            row["fetuses"][1]["id"],
        )

    def test_05_triplets(self):

        items = self.twins + [
            {
                "fetus_number": 3,
                "identifier_label": "Baby C",
            }
        ]

        row = self.create(
            fetal_count=3,
            fetuses=items,
        )

        self.assertEqual(row["registered_fetal_count"], 3)

    def test_06_higher_order(self):

        items = [
            {
                "fetus_number": number,
                "identifier_label": f"Fetus {number}",
            }
            for number in range(1, 6)
        ]

        row = self.create(fetuses=items)

        self.assertEqual(row["fetal_count"], 5)

    def test_07_pending_identity_registration(self):

        row = self.create(fetal_count=2)

        self.assertEqual(row["identity_status"], "pending")

    def test_08_duplicate_active(self):

        self.create()

        self.assertEqual(self.post().status_code, 409)

    def test_09_invalid_fetal_count(self):

        self.reject(fetal_count=0)

    def test_10_mismatched_fetal_count(self):

        self.reject(
            fetal_count=1,
            fetuses=self.twins,
        )

    def test_11_duplicate_number(self):

        self.reject(
            fetuses=[
                self.twins[0],
                self.twins[1] | {"fetus_number": 1},
            ]
        )

    def test_12_duplicate_label(self):

        self.reject(
            fetuses=[
                self.twins[0],
                self.twins[1] | {
                    "identifier_label": "  BABY A  "
                },
            ]
        )

    def test_13_negative_parity(self):

        self.reject(parity=-1)

    def test_14_invalid_gravidity(self):

        self.reject(gravidity=0)

    def test_15_invalid_obstetric_counts(self):

        self.reject(gravidity=1, parity=2)

    def test_16_future_lmp(self):

        self.reject(
            last_menstrual_period=(
                date.today() + timedelta(days=5)
            ).isoformat()
        )

    def test_17_invalid_due_date(self):

        self.reject(
            last_menstrual_period="2025-05-01",
            estimated_due_date="2025-04-01",
        )

    def test_18_missing_reference_age(self):

        self.reject(
            dating_reference_date="2025-05-01"
        )

    def test_19_missing_reference_date(self):

        self.reject(
            gestational_age_days_at_reference=100
        )

    def test_20_reference_dating(self):

        row = self.create(
            dating_reference_date="2025-05-01",
            gestational_age_days_at_reference=100,
        )

        self.assertEqual(
            row["gestational_age_days_at_reference"],
            100,
        )

    def test_21_completed_requires_end(self):

        self.reject(status="completed")

    def test_22_active_rejects_end(self):

        self.reject(
            pregnancy_end_date="2025-05-01"
        )

    def test_23_historical_registration(self):

        row = self.create(
            status="completed",
            pregnancy_end_date="2025-05-01",
        )

        self.assertEqual(row["status"], "completed")

    def test_24_multiple_historical_pregnancies(self):

        for year in [2020, 2022, 2024]:

            self.create(
                status="completed",
                pregnancy_end_date=f"{year}-06-01",
            )

        self.create()

        result = self.client.get(self.url)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["total"], 4)

    def test_25_active_retrieval(self):

        row = self.create()

        result = self.client.get(
            self.url + "/active"
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["id"], row["id"])

    def test_26_no_active_pregnancy(self):

        self.assertEqual(
            self.client.get(
                self.url + "/active"
            ).status_code,
            404,
        )

    def test_27_individual_retrieval(self):

        row = self.create(fetuses=self.twins)

        result = self.client.get(
            self.url + "/" + row["id"]
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json()["fetuses"]), 2)

    def test_28_cross_patient_protection(self):

        row = self.create(fetuses=self.twins)

        other = self.patient()

        url = (
            f"/patients/{other}/pregnancies/"
            + row["id"]
        )

        self.assertEqual(
            self.client.get(url).status_code,
            404,
        )

        self.assertEqual(
            self.client.get(url + "/fetuses").status_code,
            404,
        )

    def test_29_unknown_patient(self):

        response = self.client.post(
            f"/patients/{uuid4()}/pregnancies",
            json=self.payload,
        )

        self.assertEqual(response.status_code, 404)

    def test_30_inactive_patient(self):

        pid = self.patient(active=False)

        result = self.client.post(
            f"/patients/{pid}/pregnancies",
            json=self.payload,
        )

        self.assertEqual(result.status_code, 409)

    def test_31_simulation_required(self):

        self.reject(simulation_only=False)

    def test_32_client_override_rejected(self):

        self.reject(patient_id=str(uuid4()))

    def test_33_unknown_field_rejected(self):

        self.reject(unsupported_field=True)

    def test_34_later_fetal_registration(self):

        row = self.create(fetal_count=2)

        url = self.url + "/" + row["id"] + "/fetuses"

        result = self.client.post(
            url,
            json=self.payload | {"fetuses": self.twins},
        )

        self.assertEqual(
            result.status_code,
            201,
            result.text,
        )

        self.assertEqual(
            result.json()["identity_status"],
            "complete",
        )

    def test_35_duplicate_fetal_registration(self):

        row = self.create(fetuses=self.twins)

        url = self.url + "/" + row["id"] + "/fetuses"

        result = self.client.post(
            url,
            json=self.payload | {"fetuses": self.twins},
        )

        self.assertEqual(result.status_code, 409)

    def test_36_partial_fetal_registration_rejected(self):

        row = self.create(fetal_count=2)

        url = self.url + "/" + row["id"] + "/fetuses"

        result = self.client.post(
            url,
            json=self.payload | {
                "fetuses": self.twins[:1]
            },
        )

        self.assertEqual(result.status_code, 422)

        self.assertEqual(self.client.get(url).json(), [])

    def test_37_pagination(self):

        self.create(status="closed")
        self.create(status="closed")
        self.create()

        result = self.client.get(
            self.url,
            params={"page": 1, "limit": 2},
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json()["pregnancies"]), 2)
        self.assertTrue(result.json()["has_next"])

    def test_38_date_before_patient_birth(self):

        self.reject(
            last_menstrual_period="1980-01-01"
        )

    def test_39_atomic_registration_rollback(self):

        items = [
            self.twins[0],
            self.twins[1] | {
                "identified_on": "1980-01-01"
            },
        ]

        self.reject(fetuses=items)

        total = self.db.scalar(
            select(func.count())
            .select_from(PregnancyEpisode)
            .where(PregnancyEpisode.patient_id == self.pid)
        )

        self.assertEqual(total, 0)

    def test_40_fetal_history(self):

        row = self.create(fetuses=self.twins)

        result = self.client.get(
            self.url + "/" + row["id"] + "/fetuses"
        )

        self.assertEqual(result.status_code, 200)

        items = result.json()

        self.assertEqual(len(items), 2)

        self.assertEqual(
            [item["fetus_number"] for item in items],
            [1, 2],
        )

        self.assertTrue(
            all(
                item["pregnancy_id"] == row["id"]
                for item in items
            )
        )

    def test_41_nonsequential_identity_rejected(self):

        self.reject(
            fetuses=[
                {
                    "fetus_number": 2,
                    "identifier_label": "Baby B",
                }
            ]
        )

    def test_42_future_identification_rejected(self):

        self.reject(
            fetuses=[
                self.twins[0] | {
                    "identified_on": (
                        date.today() + timedelta(days=5)
                    ).isoformat()
                }
            ]
        )

    def test_43_empty_recorder_rejected(self):

        self.reject(recorded_by="   ")

    def test_44_closed_fetal_registration_rejected(self):

        row = self.create(status="closed")

        result = self.client.post(
            self.url + "/" + row["id"] + "/fetuses",
            json=self.payload | {"fetuses": self.twins},
        )

        self.assertEqual(result.status_code, 409)

    def test_45_cross_patient_write_rejected(self):

        row = self.create(fetal_count=2)
        other = self.patient()

        result = self.client.post(
            f"/patients/{other}/pregnancies/"
            + row["id"] + "/fetuses",
            json=self.payload | {"fetuses": self.twins},
        )

        self.assertEqual(result.status_code, 404)

        self.assertEqual(
            self.client.get(
                self.url + "/" + row["id"] + "/fetuses"
            ).json(),
            [],
        )
