import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal

from app.models import (
    Patient,
    ClinicalObservation,
    NEWS2Assessment,
)


class NEWS2ModelTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        # Create a temporary synthetic patient
        self.patient = Patient(
            medical_record_number=(
                f"MRN-{uuid4().hex[:16].upper()}"
            ),
            first_name="Test",
            last_name="Assessment",
            date_of_birth=date(1990, 5, 15),
            sex="Male",
            blood_group="O+",
            is_active=True,
        )

        self.db.add(self.patient)
        self.db.flush()

        # Create a temporary clinical observation
        self.observation = ClinicalObservation(
            patient_id=self.patient.id,
            heart_rate=112,
            respiratory_rate=25,
            oxygen_saturation=98,
            systolic_bp=120,
            diastolic_bp=80,
            temperature_c=Decimal("36.7"),
            supplemental_oxygen=False,
            consciousness="A",
            notes="Synthetic NEWS2 database test",
            recorded_at=datetime.now(timezone.utc),
        )

        self.db.add(self.observation)
        self.db.flush()

    def create_assessment(self, **overrides):

        data = {
            "observation_id": self.observation.id,
            "scoring_version": "NEWS2-DEMO-1.0",
            "oxygen_scale": 1,
            "scale2_confirmed": False,
            "age_at_assessment": 36,
            "heart_rate_score": 2,
            "respiratory_rate_score": 3,
            "oxygen_saturation_score": 0,
            "supplemental_oxygen_score": 0,
            "systolic_bp_score": 0,
            "temperature_score": 0,
            "consciousness_score": 0,
        }

        data.update(overrides)

        assessment = NEWS2Assessment(**data)

        self.db.add(assessment)
        self.db.flush()
        self.db.refresh(assessment)

        return assessment

    def assert_constraint_violation(self, **overrides):

        with self.assertRaises(IntegrityError) as error:

            self.create_assessment(**overrides)

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23514",
        )

    # 1. Verify assessment creation
    def test_assessment_creation(self):

        assessment = self.create_assessment()

        self.assertEqual(
            assessment.observation_id,
            self.observation.id,
        )

        self.assertEqual(
            assessment.scoring_version,
            "NEWS2-DEMO-1.0",
        )

    # 2. Verify automatic UUID generation
    def test_assessment_uuid(self):

        assessment = self.create_assessment()

        self.assertIsInstance(
            assessment.id,
            UUID,
        )

    # 3. Verify computed aggregate score
    def test_computed_total_score(self):

        assessment = self.create_assessment()

        self.assertEqual(
            assessment.total_score,
            5,
        )

    # 4. Verify zero aggregate score
    def test_zero_total_score(self):

        assessment = self.create_assessment(
            heart_rate_score=0,
            respiratory_rate_score=0,
        )

        self.assertEqual(
            assessment.total_score,
            0,
        )

        self.assertFalse(
            assessment.has_three_point_component
        )

    # 5. Verify component breakdown
    def test_component_breakdown(self):

        assessment = self.create_assessment()

        components = assessment.component_scores

        self.assertEqual(len(components), 7)

        self.assertEqual(
            components["heart_rate"],
            2,
        )

        self.assertEqual(
            components["respiratory_rate"],
            3,
        )

        self.assertEqual(
            sum(components.values()),
            assessment.total_score,
        )

    # 6. Identify three-point components
    def test_three_point_component(self):

        assessment = self.create_assessment()

        self.assertTrue(
            assessment.has_three_point_component
        )

        self.assertEqual(
            assessment.three_point_fields,
            ["respiratory_rate"],
        )

    # 7. Verify automatic timestamp
    def test_creation_timestamp(self):

        assessment = self.create_assessment()

        self.assertIsNotNone(
            assessment.created_at
        )

    # 8. Prevent duplicate assessments
    def test_duplicate_assessment(self):

        self.create_assessment()

        with self.assertRaises(IntegrityError) as error:

            self.create_assessment()

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23505",
        )

    # 9. Allow different scoring versions
    def test_different_scoring_versions(self):

        first = self.create_assessment(
            scoring_version="NEWS2-DEMO-1.0"
        )

        second = self.create_assessment(
            scoring_version="NEWS2-DEMO-2.0"
        )

        self.assertNotEqual(
            first.id,
            second.id,
        )

    # 10. Reject invalid oxygen scale
    def test_invalid_oxygen_scale(self):

        self.assert_constraint_violation(
            oxygen_scale=3
        )

    # 11. Reject unconfirmed Scale 2
    def test_unconfirmed_scale_two(self):

        self.assert_constraint_violation(
            oxygen_scale=2,
            scale2_confirmed=False,
        )

    # 12. Reject invalid component scores
    def test_invalid_component_score(self):

        self.assert_constraint_violation(
            heart_rate_score=4
        )

    # 13. Reject unsupported age
    def test_underage_assessment(self):

        self.assert_constraint_violation(
            age_at_assessment=15
        )

    # 14. Reject nonexistent observation
    def test_nonexistent_observation(self):

        with self.assertRaises(IntegrityError) as error:

            self.create_assessment(
                observation_id=uuid4()
            )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23503",
        )

    # 15. Verify total recalculation
    def test_automatic_score_recalculation(self):

        assessment = self.create_assessment()

        self.assertEqual(
            assessment.total_score,
            5,
        )

        assessment.heart_rate_score = 3

        self.db.flush()
        self.db.refresh(assessment)

        self.assertEqual(
            assessment.total_score,
            6,
        )


if __name__ == "__main__":
    unittest.main()