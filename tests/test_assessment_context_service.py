"""Assessment context service integration tests."""

import unittest

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.database import SessionLocal

from app.models import (
    Patient,
    ClinicalObservation,
    AssessmentContextRecord,
)

from app.services.assessment_context import (
    AssessmentContextError,
    DuplicateAssessmentContextError,
    create_assessment_context,
    get_assessment_context,
)


class AssessmentContextServiceTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        self.patient = Patient(

            medical_record_number=(
                "MRN-" + uuid4().hex[:14].upper()
            ),

            first_name="Synthetic",

            last_name="Eligibility",

            date_of_birth=date(1990, 5, 15),

            sex="Male",

            blood_group="O+",

            is_active=True,

        )

        self.db.add(self.patient)
        self.db.flush()

        self.observation = ClinicalObservation(

            patient_id=self.patient.id,

            heart_rate=88,

            respiratory_rate=18,

            oxygen_saturation=98,

            systolic_bp=120,

            diastolic_bp=80,

            temperature_c=36.8,

            supplemental_oxygen=False,

            consciousness="A",

            recorded_at=datetime(
                2026, 12, 20, 12, 0,
                tzinfo=timezone.utc,
            ),

        )

        self.db.add(self.observation)
        self.db.flush()

    def create(self, **changes):

        values = {

            "observation": self.observation,

            "patient": self.patient,

            "observation_date":
                self.observation.recorded_at.date(),

            "eligible_adult_demo": True,

            "pregnant": False,

            "postpartum": False,

            "setting": "General ward",

            "supported_setting": True,

            "ai_model_population_confirmed": True,

        }

        values.update(changes)

        return create_assessment_context(
            self.db,
            **values,
        )

    def test_01_snapshot_creation(self):

        record = self.create()

        self.assertIsNotNone(record.id)

    def test_02_observation_identity(self):

        record = self.create()

        self.assertEqual(
            record.observation_id,
            self.observation.id,
        )

    def test_03_historical_age(self):

        record = self.create()

        self.assertEqual(record.age_years, 36)

    def test_04_adult_news2(self):

        self.assertTrue(
            self.create().news2_eligible
        )

    def test_05_adult_alerts(self):

        self.assertTrue(
            self.create().adult_alerts_eligible
        )

    def test_06_ai_eligibility(self):

        self.assertTrue(
            self.create().ai_eligible
        )

    def test_07_neonatal_exclusion(self):

        self.patient.date_of_birth = date(
            2026, 12, 15
        )

        record = self.create(
            setting="Neonatal",
            supported_setting=False,
        )

        self.assertEqual(record.calendar_days, 5)
        self.assertFalse(record.news2_eligible)
        self.assertFalse(record.ai_eligible)
        self.assertTrue(record.documentation_eligible)

    def test_08_paediatric_exclusion(self):

        self.patient.date_of_birth = date(
            2018, 1, 1
        )

        record = self.create()

        self.assertFalse(record.adult_alerts_eligible)
        self.assertFalse(record.ai_eligible)
        self.assertFalse(record.news2_eligible)

    def test_09_pregnancy_exclusion(self):

        record = self.create(pregnant=True)

        self.assertFalse(record.news2_eligible)
        self.assertFalse(record.ai_eligible)
        self.assertTrue(record.documentation_eligible)

    def test_10_postpartum_exclusion(self):

        record = self.create(postpartum=True)

        self.assertFalse(record.news2_eligible)

    def test_11_unknown_pregnancy(self):

        record = self.create(pregnant=None)

        self.assertFalse(record.news2_eligible)

    def test_12_unknown_postpartum(self):

        record = self.create(postpartum=None)

        self.assertFalse(record.ai_eligible)

    def test_13_model_restriction(self):

        record = self.create(
            ai_model_population_confirmed=False
        )

        self.assertFalse(record.ai_eligible)
        self.assertTrue(record.news2_eligible)

    def test_14_setting_restriction(self):

        record = self.create(
            supported_setting=False
        )

        self.assertFalse(record.news2_eligible)

    def test_15_duplicate_prevention(self):

        self.create()

        with self.assertRaises(
            DuplicateAssessmentContextError
        ):

            self.create()

    def test_16_patient_mismatch(self):

        other = Patient(

            id=uuid4(),

            first_name="Other",

            last_name="Synthetic",

            date_of_birth=date(1980, 1, 1),

            sex="Other",

            is_active=True,

        )

        with self.assertRaises(
            AssessmentContextError
        ):

            self.create(patient=other)

    def test_17_inactive_patient(self):

        self.patient.is_active = False

        with self.assertRaises(
            AssessmentContextError
        ):

            self.create()

    def test_18_retrieval(self):

        original = self.create()

        loaded = get_assessment_context(
            self.db,
            self.observation.id,
        )

        self.assertEqual(original.id, loaded.id)

    def test_19_exclusion_reasons(self):

        record = self.create(pregnant=True)

        self.assertIn(
            "PREGNANCY_CONTEXT_UNSUPPORTED",
            record.exclusion_reasons["news2"],
        )

    def test_20_policy_version(self):

        record = self.create()

        self.assertEqual(
            record.policy_version,
            "simulation-1.0",
        )

    def test_21_simulation_only(self):

        self.assertTrue(
            self.create().simulation_only
        )

    def test_22_missing_setting(self):

        with self.assertRaises(
            AssessmentContextError
        ):

            self.create(setting=None)

    def test_23_invalid_boolean(self):

        with self.assertRaises(
            AssessmentContextError
        ):

            self.create(pregnant="false")

    def test_24_transaction_rollback(self):

        record = self.create()

        record_id = record.id

        self.db.rollback()

        result = self.db.scalar(
            select(AssessmentContextRecord)
            .where(
                AssessmentContextRecord.id
                == record_id
            )
        )

        self.assertIsNone(result)

    def test_25_observation_date_mismatch(self):

        with self.assertRaises(
            AssessmentContextError
        ):

            self.create(
                observation_date=date(2025, 1, 1)
            )
