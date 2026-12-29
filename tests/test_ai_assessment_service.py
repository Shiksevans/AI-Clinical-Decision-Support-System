"""WardLight AI assessment persistence and history tests."""

import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app

from app.ml.dataset import FEATURES, generate
from app.ml.train import train

from app.models import (
    AIAssessment,
    ClinicalObservation,
    Patient,
)

from app.routers import ai

from app.services.ai_assessment import (
    assess_observation,
)


class AssessmentServiceTests(unittest.TestCase):

    # --------------------------------------------------
    # Machine learning test resources
    # --------------------------------------------------

    @classmethod
    def setUpClass(cls):

        df = generate(
            rows=10000,
            seed=42,
        )

        model, _ = train(df)

        cls.bundle = {
            "model": model,
            "version": "1.1.0",
            "threshold": 0.55,
            "features": FEATURES,
        }

        cls.reference = df.loc[
            df["split"] == "train",
            FEATURES,
        ].median().to_dict()

    # --------------------------------------------------
    # Database test setup
    # --------------------------------------------------

    def setUp(self):

        connection = self.enterContext(
            engine.connect()
        )

        self.addCleanup(
            connection.begin().rollback
        )

        self.db = self.enterContext(
            Session(
                bind=connection,
                join_transaction_mode="rollback_only",
            )
        )

        # Create a synthetic patient.
        patient = Patient(
            medical_record_number=(
                "MRN-" + uuid4().hex[:14].upper()
            ),
            first_name="Test",
            last_name="Synthetic",
            sex="Male",
            blood_group="O+",
            is_active=True,
            date_of_birth=date(1990, 5, 15),
        )

        self.db.add(patient)
        self.db.flush()

        # Create a synthetic clinical observation.
        obs = ClinicalObservation(
            patient_id=patient.id,
            heart_rate=109,
            respiratory_rate=26,
            oxygen_saturation=90,
            systolic_bp=131,
            diastolic_bp=88,
            temperature_c=Decimal("36.8"),
            supplemental_oxygen=False,
            consciousness="A",
            recorded_at=datetime.now(timezone.utc),
        )

        self.db.add(obs)
        self.db.flush()

        self.oid = obs.id

        from app.services.assessment_context import (
            create_assessment_context,
        )

        self.ctx = create_assessment_context(

            self.db,

            observation=obs,

            patient=patient,

            observation_date=(
                obs.recorded_at.date()
            ),

            eligible_adult_demo=True,

            pregnant=False,

            postpartum=False,

            setting="General ward",

            supported_setting=True,

            ai_model_population_confirmed=True,

        )

        self.enterContext(

            patch(
                "app.services.observation.APPROVED_AI_VERSIONS",
                frozenset({
                    self.bundle["version"]
                }),
            )

        )

    # --------------------------------------------------
    # Shared assessment creation helper
    # --------------------------------------------------

    def save(self):

        return assess_observation(
            self.db,
            self.oid,
            self.bundle,
            self.reference,
        )

    # --------------------------------------------------
    # Test 1: Assessment snapshot persistence
    # --------------------------------------------------

    def blocked(self, reason):

        from fastapi import HTTPException

        self.db.flush()

        with patch(
            "app.services.ai_assessment.explain"
        ) as inference:

            with self.assertRaises(
                HTTPException
            ) as exc:

                self.save()

            self.assertEqual(
                exc.exception.status_code,
                409,
            )

            self.assertEqual(
                exc.exception.detail["code"],
                reason,
            )

            inference.assert_not_called()

        self.assertIsNone(

            self.db.scalar(

                select(AIAssessment.id)

                .where(
                    AIAssessment.observation_id
                    == self.oid
                )

            )

        )


    def test_denied_missing(self):

        self.db.delete(self.ctx)

        self.blocked(
            "ASSESSMENT_CONTEXT_MISSING"
        )


    def test_denied_model(self):

        with patch(
            "app.services.observation.APPROVED_AI_VERSIONS",
            frozenset({"other"}),
        ):

            self.blocked(
                "MODEL_NOT_APPROVED"
            )


    def test_denied_context(self):

        self.ctx.ai_eligible = False

        self.blocked(
            "AI_ELIGIBILITY_UNCONFIRMED"
        )


    def test_denied_changed_birth(self):

        obs = self.db.get(
            ClinicalObservation,
            self.oid,
        )

        patient = self.db.get(
            Patient,
            obs.patient_id,
        )

        patient.date_of_birth = date(
            1991,
            1,
            1,
        )

        self.blocked(
            "BIRTH_CONTEXT_MISMATCH"
        )


    def test_denied_policy(self):

        self.ctx.policy_version = "older"

        self.blocked(
            "POLICY_MISMATCH"
        )


    def test_denied_inactive(self):

        obs = self.db.get(
            ClinicalObservation,
            self.oid,
        )

        patient = self.db.get(
            Patient,
            obs.patient_id,
        )

        patient.is_active = False

        self.blocked(
            "PATIENT_INACTIVE"
        )


    def test_old_result_preserved(self):

        saved = self.save()

        with patch(
            "app.services.observation.APPROVED_AI_VERSIONS",
            frozenset(),
        ):

            with patch(
                "app.services.ai_assessment.explain"
            ) as inference:

                self.assertEqual(
                    self.save().id,
                    saved.id,
                )

                inference.assert_not_called()


    def test_blocked_endpoint(self):

        self.db.delete(self.ctx)
        self.db.flush()

        url = (
            f"/ai/observations/"
            f"{self.oid}/assessment"
        )

        with patch.dict(
            app.dependency_overrides,
            {get_db: lambda: self.db},
        ):

            with patch.object(
                ai,
                "resources",
            ) as loader:

                with TestClient(app) as client:

                    response = client.post(url)

                    self.assertEqual(
                        response.status_code,
                        409,
                        response.text,
                    )

                    self.assertEqual(
                        response.json()["detail"]["code"],
                        "ASSESSMENT_CONTEXT_MISSING",
                    )

                    loader.assert_not_called()


    def test_snapshot(self):

        row = self.save()

        self.assertEqual(
            set(row.input_snapshot),
            set(FEATURES),
        )

        self.assertEqual(
            row.input_snapshot["temperature_c"],
            36.8,
        )

        self.assertCountEqual(
            [
                effect["feature"]
                for effect in row.feature_effects
            ],
            FEATURES,
        )

        self.assertEqual(
            row.flagged,
            row.anomaly_score > row.threshold,
        )

        self.assertTrue(
            row.simulation_only
        )

    # --------------------------------------------------
    # Test 2: Duplicate assessment prevention
    # --------------------------------------------------

    def test_repeat(self):

        first = self.save()

        with patch(
            "app.services.ai_assessment.explain",
            side_effect=AssertionError,
        ):

            second = self.save()

            self.assertEqual(
                first.id,
                second.id,
            )

    # --------------------------------------------------
    # Test 3: Missing observation handling
    # --------------------------------------------------

    def test_missing(self):

        result = assess_observation(
            self.db,
            uuid4(),
            self.bundle,
            self.reference,
        )

        self.assertIsNone(result)

    # --------------------------------------------------
    # Test 4: Failed machine learning inference
    # --------------------------------------------------

    def test_failure(self):

        with patch(
            "app.services.ai_assessment.explain",
            side_effect=ValueError,
        ):

            with self.assertRaises(ValueError):

                self.save()

        assessment = self.db.scalar(
            select(AIAssessment).where(
                AIAssessment.observation_id
                == self.oid
            )
        )

        self.assertIsNone(
            assessment
        )

    # --------------------------------------------------
    # Test 5: Database transaction rollback
    # --------------------------------------------------

    def test_rollback(self):

        nested = self.db.begin_nested()

        key = self.save().id

        nested.rollback()

        assessment = self.db.get(
            AIAssessment,
            key,
        )

        self.assertIsNone(
            assessment
        )

    # --------------------------------------------------
    # Test 6: Repeated API requests
    # --------------------------------------------------

    def test_api_replay(self):

        with patch.dict(
            app.dependency_overrides,
            {get_db: lambda: self.db},
        ), patch.object(
            ai,
            "resources",
            return_value=(
                self.bundle,
                self.reference,
            ),
        ), TestClient(app) as client:

            url = (
                f"/ai/observations/"
                f"{self.oid}/assessment"
            )

            first = client.post(url)

            self.assertEqual(
                first.status_code,
                200,
            )

            self.assertEqual(
                first.json()["observation_id"],
                str(self.oid),
            )

            second = client.post(url)

            self.assertEqual(
                second.status_code,
                200,
            )

            self.assertEqual(
                first.json(),
                second.json(),
            )

    # --------------------------------------------------
    # Test 7: Historical AI assessment retrieval
    # --------------------------------------------------

    def test_history(self):

        patient_id = self.db.get(
            ClinicalObservation,
            self.oid,
        ).patient_id

        url = (
            f"/ai/patients/"
            f"{patient_id}/assessments"
        )

        with patch.dict(
            app.dependency_overrides,
            {get_db: lambda: self.db},
        ), TestClient(app) as client:

            # Verify empty assessment history.
            response = client.get(url)

            self.assertEqual(
                response.status_code,
                200,
            )

            self.assertEqual(
                response.json(),
                [],
            )

            # Create an AI assessment.
            row = self.save()

            # Retrieve assessment history.
            response = client.get(url)

            self.assertEqual(
                response.status_code,
                200,
            )

            records = response.json()

            self.assertEqual(
                [
                    record["id"]
                    for record in records
                ],
                [str(row.id)],
            )

            # Verify pagination.
            response = client.get(
                url + "?offset=1"
            )

            self.assertEqual(
                response.status_code,
                200,
            )

            self.assertEqual(
                response.json(),
                [],
            )

            # Verify assessment filtering.
            response = client.get(
                url,
                params={
                    "flagged": not row.flagged
                },
            )

            self.assertEqual(
                response.status_code,
                200,
            )

            self.assertEqual(
                response.json(),
                [],
            )

            # Reject invalid pagination limits.
            response = client.get(
                url + "?limit=0"
            )

            self.assertEqual(
                response.status_code,
                422,
            )

            # Reject nonexistent assessments.
            response = client.get(
                f"/ai/assessments/{uuid4()}"
            )

            self.assertEqual(
                response.status_code,
                404,
            )

            # Retrieve complete assessment details.
            response = client.get(
                f"/ai/assessments/{row.id}"
            )

            self.assertEqual(
                response.status_code,
                200,
            )

            detail = response.json()

            # Verify original observation snapshot.
            self.assertEqual(
                detail["input_snapshot"],
                row.input_snapshot,
            )

            # Verify model version.
            self.assertEqual(
                detail["model_version"],
                row.model_version,
            )

            # Verify stored explanations.
            self.assertEqual(
                detail["feature_effects"],
                row.feature_effects,
            )

            # Verify stored anomaly score.
            self.assertAlmostEqual(
                detail["anomaly_score"],
                row.anomaly_score,
            )

            # Verify simulation safeguard.
            self.assertTrue(
                detail["simulation_only"]
            )


if __name__ == "__main__":
    unittest.main()
