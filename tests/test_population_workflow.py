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



    def historical_record(self, data):

        response = self.client.get(
            "/observations/" + data["id"]
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        record = response.json()

        self.assertEqual(
            record["id"],
            data["id"],
        )

        self.assertIsNotNone(
            record["historical_assessment"]
        )

        return record["historical_assessment"]

    def test_17_historical_adult_context(self):

        data = self.submit()
        history = self.historical_record(data)
        context = history["context"]

        self.assertEqual(
            context["id"],
            data["scoring_at_creation"]["context_id"],
        )

        self.assertEqual(
            context["setting"],
            "General ward",
        )

        self.assertTrue(context["news2_eligible"])
        self.assertTrue(context["adult_alerts_eligible"])
        self.assertTrue(history["news2_saved"])
        self.assertFalse(history["ai_saved"])

        self.assertGreater(
            history["saved_alert_count"],
            0,
        )

        self.assertTrue(context["simulation_only"])

    def test_18_historical_neonatal_context(self):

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

        history = self.historical_record(data)
        context = history["context"]

        self.assertEqual(context["age_years"], 0)
        self.assertEqual(context["calendar_days"], 8)
        self.assertFalse(context["news2_eligible"])
        self.assertFalse(context["adult_alerts_eligible"])
        self.assertFalse(history["news2_saved"])
        self.assertFalse(history["ai_saved"])

        self.assertEqual(
            history["saved_alert_count"],
            0,
        )

    def test_19_historical_pregnancy_context(self):

        data = self.submit(
            pregnant=True,
            eligible_adult_demo=False,
            calculate_news2=False,
            oxygen_scale=None,
        )

        history = self.historical_record(data)
        context = history["context"]

        self.assertTrue(context["pregnant"])
        self.assertFalse(context["news2_eligible"])

        self.assertEqual(
            context["exclusion_reasons"],
            data["scoring_at_creation"]["exclusions"],
        )

    def test_20_historical_unknown_context(self):

        data = self.submit(
            pregnant=None,
            postpartum=None,
            eligible_adult_demo=False,
            calculate_news2=False,
            oxygen_scale=None,
        )

        history = self.historical_record(data)
        context = history["context"]

        self.assertIsNone(context["pregnant"])
        self.assertIsNone(context["postpartum"])
        self.assertFalse(context["news2_eligible"])
        self.assertFalse(context["ai_eligible"])

    def test_21_historical_latest_endpoint(self):

        data = self.submit()

        response = self.client.get(
            self.url + "/latest"
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        record = response.json()

        self.assertEqual(record["id"], data["id"])

        self.assertEqual(
            record["historical_assessment"],
            self.historical_record(data),
        )

    def test_22_historical_paginated_endpoint(self):

        data = self.submit()

        response = self.client.get(
            self.url,
            params={"page": 1, "limit": 10},
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        rows = response.json()["observations"]

        row = next(
            item for item in rows
            if item["id"] == data["id"]
        )

        self.assertEqual(
            row["historical_assessment"],
            self.historical_record(data),
        )

    def test_23_historical_unrequested_news2(self):

        data = self.submit(
            calculate_news2=False,
            oxygen_scale=None,
        )

        history = self.historical_record(data)

        self.assertTrue(
            history["context"]["news2_eligible"]
        )

        self.assertFalse(history["news2_saved"])

    def test_24_historical_policy_preserved(self):

        data = self.submit()

        history = self.historical_record(data)

        self.assertEqual(
            history["context"]["policy_version"],
            data["scoring_at_creation"]["policy"],
        )

        self.assertEqual(
            history["context"]["observation_id"],
            data["id"],
        )

        self.assertTrue(
            history["context"]["evaluated_at"]
        )

    def test_25_historical_legacy_observation(self):

        from decimal import Decimal

        legacy = ClinicalObservation(
            patient_id=self.pid,
            heart_rate=80,
            respiratory_rate=18,
            oxygen_saturation=98,
            systolic_bp=120,
            diastolic_bp=80,
            temperature_c=Decimal("36.7"),
            supplemental_oxygen=False,
            consciousness="A",
            recorded_at=datetime(
                2026, 12, 27, 10, 0,
                tzinfo=timezone.utc,
            ),
        )

        self.db.add(legacy)
        self.db.flush()

        oid = str(legacy.id)

        self.db.commit()

        history = self.historical_record(
            {"id": oid}
        )

        self.assertIsNone(history["context"])
        self.assertFalse(history["news2_saved"])
        self.assertFalse(history["ai_saved"])

        self.assertEqual(
            history["saved_alert_count"],
            0,
        )

    def test_26_history_does_not_recalculate_age(self):

        data = self.submit()

        before = self.historical_record(data)

        self.patient.date_of_birth = date(
            1980, 1, 1
        )

        self.db.commit()

        after = self.historical_record(data)

        self.assertEqual(
            before["context"],
            after["context"],
        )

    def test_27_historical_multiple_observations(self):

        first = self.submit()

        second = self.submit(
            calculate_news2=False,
            oxygen_scale=None,
            recorded_at=datetime(
                2026, 12, 28, 11, 0,
                tzinfo=timezone.utc,
            ).isoformat(),
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        rows = {
            row["id"]: row["historical_assessment"]
            for row in response.json()["observations"]
        }

        self.assertTrue(
            rows[first["id"]]["news2_saved"]
        )

        self.assertFalse(
            rows[second["id"]]["news2_saved"]
        )

        self.assertNotEqual(
            rows[first["id"]]["context"]["id"],
            rows[second["id"]]["context"]["id"],
        )

    def test_28_history_read_does_not_create_records(self):

        data = self.submit()

        models = [
            ClinicalObservation,
            AssessmentContextRecord,
            NEWS2Assessment,
            AIAssessment,
            ClinicalAlert,
        ]

        def counts():
            return [
                self.db.scalar(
                    select(func.count()).select_from(model)
                )
                for model in models
            ]

        before = counts()

        for _ in range(3):
            self.historical_record(data)

        after = counts()

        self.assertEqual(before, after)
