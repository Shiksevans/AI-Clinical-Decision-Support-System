"""Database integrity tests for WardLight AI assessments."""

import unittest
import uuid

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal

from app.models import (
    Patient,
    ClinicalObservation,
    AIAssessment,
)


class AIAssessmentModelTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        # Ensure cleanup even if fixture creation fails.
        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        # Create a synthetic patient.
        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid.uuid4().hex[:14].upper()}"
            ),
            first_name="Synthetic",
            last_name="Assessment",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        # Create a synthetic clinical observation.
        self.observation = ClinicalObservation(
            patient_id=self.patient.id,
            heart_rate=109,
            respiratory_rate=26,
            oxygen_saturation=90,
            systolic_bp=131,
            diastolic_bp=88,
            temperature_c=Decimal("36.8"),
            supplemental_oxygen=False,
            consciousness="A",
            notes="Synthetic AI assessment test.",
            recorded_at=datetime.now(timezone.utc),
        )

        self.db.add(self.observation)
        self.db.flush()

        # Synthetic feature explanation.
        self.effects = [
            {
                "feature": "oxygen_saturation",
                "observed": 90.0,
                "reference": 97.0,
                "score_drop": 0.078308,
            },
            {
                "feature": "respiratory_rate",
                "observed": 26.0,
                "reference": 16.0,
                "score_drop": 0.053412,
            },
            {
                "feature": "heart_rate",
                "observed": 109.0,
                "reference": 78.0,
                "score_drop": 0.052812,
            },
        ]

        # Original model input snapshot.
        self.snapshot = {
            "heart_rate": 109,
            "respiratory_rate": 26,
            "oxygen_saturation": 90,
            "systolic_bp": 131,
            "diastolic_bp": 88,
            "temperature_c": 36.8,
        }

    def create_assessment(self, **changes):

        values = {
            "observation_id": self.observation.id,
            "model_version": "1.1.0",
            "anomaly_score": 0.643453,
            "threshold": 0.545762,
            "feature_effects": self.effects,
            "input_snapshot": self.snapshot,
        }

        values.update(changes)

        assessment = AIAssessment(**values)

        self.db.add(assessment)
        self.db.flush()
        self.db.refresh(assessment)

        return assessment

    def assert_constraint_violation(
        self,
        constraint_name,
        **changes,
    ):

        with self.assertRaises(IntegrityError) as error:

            with self.db.begin_nested():

                self.create_assessment(**changes)

        self.assertEqual(
            error.exception.orig.diag.constraint_name,
            constraint_name,
        )

    # --------------------------------------------------
    # Test 1: Assessment creation
    # --------------------------------------------------

    def test_assessment_creation(self):

        assessment = self.create_assessment()

        self.assertEqual(
            assessment.model_version,
            "1.1.0",
        )

        self.assertEqual(
            assessment.algorithm,
            "IsolationForest",
        )

        self.assertTrue(
            assessment.simulation_only
        )

        self.assertAlmostEqual(
            assessment.anomaly_score,
            0.643453,
        )

    # --------------------------------------------------
    # Test 2: Automatic UUID
    # --------------------------------------------------

    def test_automatic_uuid(self):

        assessment = self.create_assessment()

        self.assertIsInstance(
            assessment.id,
            uuid.UUID,
        )

    # --------------------------------------------------
    # Test 3: Automatic timestamp
    # --------------------------------------------------

    def test_automatic_timestamp(self):

        assessment = self.create_assessment()

        self.assertIsInstance(
            assessment.created_at,
            datetime,
        )

        self.assertIsNotNone(
            assessment.created_at.utcoffset()
        )

    # --------------------------------------------------
    # Test 4: Observation relationship
    # --------------------------------------------------

    def test_observation_relationship(self):

        assessment = self.create_assessment()

        self.assertEqual(
            assessment.observation_id,
            self.observation.id,
        )

        self.assertEqual(
            assessment.observation.patient_id,
            self.patient.id,
        )

    # --------------------------------------------------
    # Test 5: Duplicate prevention
    # --------------------------------------------------

    def test_duplicate_assessment(self):

        self.create_assessment()

        self.assert_constraint_violation(
            "uq_ai_observation_model_version"
        )

    # --------------------------------------------------
    # Test 6: Multiple model versions
    # --------------------------------------------------

    def test_multiple_model_versions(self):

        first = self.create_assessment(
            model_version="1.0.0",
        )

        second = self.create_assessment(
            model_version="1.1.0",
        )

        self.assertNotEqual(
            first.id,
            second.id,
        )

        self.assertEqual(
            first.observation_id,
            second.observation_id,
        )

    # --------------------------------------------------
    # Test 7: Invalid anomaly scores
    # --------------------------------------------------

    def test_invalid_anomaly_score(self):

        for score in [-0.01, 1.01]:

            with self.subTest(score=score):

                self.assert_constraint_violation(
                    "ck_ai_anomaly_score_range",
                    anomaly_score=score,
                )

    # --------------------------------------------------
    # Test 8: Invalid thresholds
    # --------------------------------------------------

    def test_invalid_threshold(self):

        for threshold in [-0.01, 1.01]:

            with self.subTest(threshold=threshold):

                self.assert_constraint_violation(
                    "ck_ai_threshold_range",
                    threshold=threshold,
                )

    # --------------------------------------------------
    # Test 9: Automatic positive flag
    # --------------------------------------------------

    def test_flagged_assessment(self):

        assessment = self.create_assessment(
            anomaly_score=0.75,
            threshold=0.55,
        )

        self.assertTrue(
            assessment.flagged
        )

        self.assertEqual(
            assessment.assessment_status,
            "FLAGGED",
        )

        self.assertAlmostEqual(
            assessment.score_difference,
            0.20,
        )

    # --------------------------------------------------
    # Test 10: Automatic negative flag
    # --------------------------------------------------

    def test_unflagged_assessment(self):

        assessment = self.create_assessment(
            anomaly_score=0.30,
            threshold=0.55,
        )

        self.assertFalse(
            assessment.flagged
        )

        self.assertEqual(
            assessment.assessment_status,
            "UNFLAGGED",
        )

    # --------------------------------------------------
    # Test 11: Exact decision boundary
    # --------------------------------------------------

    def test_exact_threshold_boundary(self):

        assessment = self.create_assessment(
            anomaly_score=0.55,
            threshold=0.55,
        )

        self.assertFalse(
            assessment.flagged
        )

        self.assertAlmostEqual(
            assessment.score_difference,
            0.0,
        )

    # --------------------------------------------------
    # Test 12: Feature explanation persistence
    # --------------------------------------------------

    def test_feature_effects_persistence(self):

        assessment = self.create_assessment()

        assessment_id = assessment.id

        self.db.expunge(assessment)

        saved = self.db.get(
            AIAssessment,
            assessment_id,
        )

        self.assertEqual(
            saved.feature_effects,
            self.effects,
        )

        self.assertEqual(
            saved.top_feature,
            "oxygen_saturation",
        )

    # --------------------------------------------------
    # Test 13: Input snapshot persistence
    # --------------------------------------------------

    def test_input_snapshot_persistence(self):

        assessment = self.create_assessment()

        assessment_id = assessment.id

        self.db.expunge(assessment)

        saved = self.db.get(
            AIAssessment,
            assessment_id,
        )

        self.assertEqual(
            saved.input_snapshot,
            self.snapshot,
        )

        self.assertEqual(
            saved.input_snapshot["heart_rate"],
            109,
        )

    # --------------------------------------------------
    # Test 14: Simulation-only enforcement
    # --------------------------------------------------

    def test_simulation_only_enforcement(self):

        self.assert_constraint_violation(
            "ck_ai_simulation_only",
            simulation_only=False,
        )

    # --------------------------------------------------
    # Test 15: Foreign key and history preservation
    # --------------------------------------------------

    def test_foreign_key_integrity(self):

        with self.assertRaises(IntegrityError) as error:

            with self.db.begin_nested():

                self.create_assessment(
                    observation_id=uuid.uuid4(),
                )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23503",
        )

        assessment = self.create_assessment()

        with self.assertRaises(IntegrityError) as error:

            with self.db.begin_nested():

                self.db.execute(
                    delete(ClinicalObservation).where(
                        ClinicalObservation.id
                        == self.observation.id
                    )
                )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23001",
        )

        self.db.refresh(assessment)

        self.assertEqual(
            assessment.observation_id,
            self.observation.id,
        )


if __name__ == "__main__":
    unittest.main()