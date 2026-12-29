"""Synthetic end-to-end population eligibility API tests."""

import unittest

from datetime import date, datetime, timezone
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.main import app

from app.database import engine, get_db

from app.models import (
    Patient,
    ClinicalObservation,
    ClinicalAlert,
    NEWS2Assessment,
    AIAssessment,
    AssessmentContextRecord,
)


class PopulationWorkflowTests(unittest.TestCase):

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

        self.patient = Patient(

            medical_record_number=(
                "MRN-" + uuid4().hex[:14].upper()
            ),

            first_name="Synthetic",

            last_name="Workflow",

            date_of_birth=date(1990, 5, 15),

            sex="Female",

            blood_group="O+",

            is_active=True,

        )

        self.db.add(self.patient)
        self.db.flush()

        self.pid = self.patient.id

        self.db.commit()

        self.url = (
            f"/patients/{self.pid}/observations"
        )

        self.payload = {

            "heart_rate": 112,

            "respiratory_rate": 25,

            "oxygen_saturation": 98,

            "systolic_bp": 120,

            "diastolic_bp": 80,

            "temperature_c": 36.7,

            "supplemental_oxygen": False,

            "consciousness": "A",

            "recorded_at": datetime(
                2026, 12, 28, 10, 0,
                tzinfo=timezone.utc,
            ).isoformat(),

            "eligible_adult_demo": True,

            "setting": "General ward",

            "pregnant": False,

            "postpartum": False,

            "calculate_news2": True,

            "oxygen_scale": 1,

            "calculate_ai": False,

        }


    def submit(self, **changes):

        payload = {
            **self.payload,
            **changes,
        }

        response = self.client.post(
            self.url,
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        data = response.json()

        self.assertIsNotNone(
            data.get("scoring_at_creation")
        )

        return data


    def count(self, model, observation_id):

        return self.db.scalar(

            select(func.count())
            .select_from(model)
            .where(
                model.observation_id
                == UUID(observation_id)
            )

        )


    def withheld(self, data):

        result = data["scoring_at_creation"]

        self.assertFalse(
            result["alerts_evaluated"]
        )

        self.assertFalse(
            result["news2_generated"]
        )

        self.assertFalse(
            result["ai_generated"]
        )

        for model in [
            ClinicalAlert,
            NEWS2Assessment,
            AIAssessment,
        ]:

            self.assertEqual(
                self.count(model, data["id"]),
                0,
            )

        self.assertEqual(
            self.count(
                AssessmentContextRecord,
                data["id"],
            ),
            1,
        )


    def test_01_eligible_adult(self):

        data = self.submit()

        result = data["scoring_at_creation"]

        self.assertTrue(
            result["alerts_evaluated"]
        )

        self.assertTrue(
            result["news2_generated"]
        )

        self.assertGreater(
            self.count(
                ClinicalAlert,
                data["id"],
            ),
            0,
        )

        self.assertEqual(
            self.count(
                NEWS2Assessment,
                data["id"],
            ),
            1,
        )


    def test_02_neonatal_documentation(self):

        self.patient.date_of_birth = date(
            2026, 12, 20
        )

        self.db.commit()

        data = self.submit(

            eligible_adult_demo=False,

            setting="Neonatal",

            pregnant=None,

            postpartum=None,

            calculate_news2=False,

            oxygen_scale=None,

        )

        self.withheld(data)

        self.assertEqual(
            data["scoring_at_creation"]["calendar_days"],
            8,
        )


    def test_03_paediatric_documentation(self):

        self.patient.date_of_birth = date(
            2018, 1, 1
        )

        self.db.commit()

        data = self.submit(

            eligible_adult_demo=False,

            setting="Paediatrics",

            pregnant=None,

            postpartum=None,

            calculate_news2=False,

            oxygen_scale=None,

        )

        self.withheld(data)


    def test_04_pregnancy_exclusion(self):

        data = self.submit(

            pregnant=True,

            calculate_news2=False,

            oxygen_scale=None,

            calculate_ai=True,

        )

        self.withheld(data)

        self.assertIn(

            "PREGNANCY_CONTEXT_UNSUPPORTED",

            data["scoring_at_creation"][
                "exclusions"
            ]["news2"],

        )


    def test_05_postpartum_exclusion(self):

        data = self.submit(

            postpartum=True,

            calculate_ai=True,

        )

        self.withheld(data)

        self.assertIn(

            "POSTPARTUM_CONTEXT_UNSUPPORTED",

            data["scoring_at_creation"][
                "exclusions"
            ]["news2"],

        )


    def test_06_unknown_pregnancy(self):

        data = self.submit(

            pregnant=None,

            calculate_news2=False,

            oxygen_scale=None,

        )

        self.withheld(data)


    def test_07_unknown_postpartum(self):

        data = self.submit(
            postpartum=None,
        )

        self.withheld(data)


    def test_08_critical_care(self):

        data = self.submit(

            setting="Critical care",

            calculate_ai=True,

        )

        self.withheld(data)


    def test_09_missing_setting(self):

        data = self.submit(
            setting=None,
        )

        self.withheld(data)


    def test_10_unapproved_ai(self):

        with patch(
            "app.services.observation.APPROVED_AI_VERSIONS",
            frozenset(),
        ):

            with patch(
                "app.services.observation.observation_resources"
            ) as loader:

                data = self.submit(
                    calculate_ai=True,
                )

                loader.assert_not_called()

        result = data["scoring_at_creation"]

        self.assertFalse(
            result["ai_generated"]
        )

        self.assertEqual(
            self.count(
                AIAssessment,
                data["id"],
            ),
            0,
        )


    def test_11_snapshot_persistence(self):

        data = self.submit()

        record = self.db.scalar(

            select(AssessmentContextRecord)
            .where(
                AssessmentContextRecord.observation_id
                == UUID(data["id"])
            )

        )

        self.assertIsNotNone(record)

        self.assertEqual(
            str(record.id),
            data["scoring_at_creation"]["context_id"],
        )

        self.assertEqual(
            record.setting,
            "General ward",
        )

        self.assertFalse(record.pregnant)
        self.assertFalse(record.postpartum)

        self.assertTrue(
            record.simulation_only
        )


    def test_12_client_override_rejected(self):

        payload = {

            **self.payload,

            "supported_setting": True,

            "ai_model_population_confirmed": True,

            "ai_eligible": True,

        }

        response = self.client.post(
            self.url,
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            422,
        )

        total = self.db.scalar(

            select(func.count())
            .select_from(ClinicalObservation)
            .where(
                ClinicalObservation.patient_id
                == self.pid
            )

        )

        self.assertEqual(total, 0)


    def test_13_inactive_patient(self):

        self.patient.is_active = False

        self.db.commit()

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            409,
        )


    def test_14_adult_age_boundary(self):

        self.patient.date_of_birth = date(
            2008, 12, 28
        )

        self.db.commit()

        data = self.submit()

        result = data["scoring_at_creation"]

        self.assertEqual(
            result["age_years"],
            18,
        )

        self.assertTrue(
            result["news2_generated"]
        )


    def test_15_underage_override_rejected(self):

        self.patient.date_of_birth = date(
            2008, 12, 29
        )

        self.db.commit()

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            422,
        )


    def test_16_direct_ai_bypass_prevention(self):

        data = self.submit(

            setting="Critical care",

            calculate_news2=False,

            oxygen_scale=None,

        )

        url = (
            "/ai/observations/"
            + data["id"]
            + "/assessment"
        )

        with patch(
            "app.routers.ai.resources"
        ) as loader:

            response = self.client.post(url)

            self.assertEqual(
                response.status_code,
                409,
                response.text,
            )

            loader.assert_not_called()

        self.assertEqual(
            self.count(
                AIAssessment,
                data["id"],
            ),
            0,
        )
