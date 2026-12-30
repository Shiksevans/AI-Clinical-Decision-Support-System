"""Database integrity tests for assessment context records."""

import unittest

from datetime import date
from uuid import uuid4

import sqlalchemy as sa

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, engine

from app.models import (
    AssessmentContextRecord,
    ClinicalObservation,
)


class AssessmentContextDatabaseTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        # Each test owns an independent synthetic observation.
        from datetime import date, datetime, timezone
        from uuid import uuid4
        from app.models import Patient, ClinicalObservation

        self.patient = Patient(

            medical_record_number=(
                "MRN-" + uuid4().hex[:14].upper()
            ),

            first_name="Synthetic",

            last_name="ContextFixture",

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
                2026, 12, 29, 12, 0,
                tzinfo=timezone.utc,
            ),

        )

        self.db.add(self.observation)
        self.db.flush()

        self.observation_id = self.observation.id

        self.assertIsNotNone(self.observation_id)

    def make_record(self, **changes):


        birth = date(1990, 5, 15)
        observed = date(2026, 12, 29)

        values = {

            "observation_id": self.observation_id,

            "date_of_birth": birth,

            "observation_date": observed,

            "age_years": 36,

            "calendar_days": (observed-birth).days,

            "population": "adult_demo_age",

            "setting": "General ward",

            "supported_setting": True,

            "eligible_adult_demo": True,

            "pregnant": False,

            "postpartum": False,

            "patient_active": True,

            "ai_model_population_confirmed": True,

            "documentation_eligible": True,

            "adult_alerts_eligible": True,

            "news2_eligible": True,

            "ai_eligible": True,

            "exclusion_reasons": {

                "documentation": [],

                "adult_alerts": [],

                "news2": [],

                "ai_assessment": [],

            },

            "policy_version": "simulation-1.0",

            "simulation_only": True,

        }

        values.update(changes)

        return AssessmentContextRecord(**values)

    def rejected(self, **changes):

        record = self.make_record(**changes)

        self.db.add(record)

        with self.assertRaises(IntegrityError):

            self.db.flush()

    def test_01_table_exists(self):

        self.assertTrue(
            sa.inspect(engine).has_table(
                "assessment_contexts"
            )
        )

    def test_02_record_creation(self):

        record = self.make_record()

        self.db.add(record)
        self.db.flush()
        self.db.refresh(record)

        self.assertIsNotNone(record.id)
        self.assertIsNotNone(record.evaluated_at)

    def test_03_duplicate_observation(self):

        first = self.make_record()

        self.db.add(first)
        self.db.flush()

        self.rejected()

    def test_04_negative_age(self):

        self.rejected(age_years=-1)

    def test_05_negative_days(self):

        self.rejected(calendar_days=-1)

    def test_06_simulation_only(self):

        self.rejected(simulation_only=False)

    def test_07_empty_policy(self):

        self.rejected(policy_version="   ")

    def test_08_empty_population(self):

        self.rejected(population="   ")

    def test_09_empty_setting(self):

        self.rejected(setting="   ")

    def test_10_underage_scoring(self):

        self.rejected(age_years=12)

    def test_11_pregnancy_scoring(self):

        self.rejected(pregnant=True)

    def test_12_unknown_pregnancy(self):

        self.rejected(pregnant=None)

    def test_13_postpartum_scoring(self):

        self.rejected(postpartum=True)

    def test_14_unknown_postpartum(self):

        self.rejected(postpartum=None)

    def test_15_inactive_patient(self):

        self.rejected(patient_active=False)

    def test_16_unconfirmed_adult(self):

        self.rejected(eligible_adult_demo=False)

    def test_17_unsupported_setting(self):

        self.rejected(supported_setting=False)

    def test_18_unknown_setting(self):

        self.rejected(supported_setting=None)

    def test_19_ai_population(self):

        self.rejected(
            ai_model_population_confirmed=False
        )

    def test_20_missing_observation(self):

        self.rejected(observation_id=uuid4())

    def test_21_missing_reasons(self):

        self.rejected(exclusion_reasons=None)

    def test_22_child_documentation(self):

        record = self.make_record(

            date_of_birth=date(2026, 12, 20),

            age_years=0,

            calendar_days=9,

            population="under_one_year",

            setting="Neonatal",

            supported_setting=False,

            eligible_adult_demo=False,

            pregnant=None,

            postpartum=None,

            adult_alerts_eligible=False,

            news2_eligible=False,

            ai_eligible=False,

            ai_model_population_confirmed=False,

            exclusion_reasons={

                "documentation": [],

                "news2": [
                    "OUTSIDE_ADULT_DEMO_AGE"
                ],

                "adult_alerts": [
                    "OUTSIDE_ADULT_DEMO_AGE"
                ],

                "ai_assessment": [
                    "OUTSIDE_ADULT_DEMO_AGE"
                ],

            },
        )

        self.db.add(record)
        self.db.flush()
        self.db.refresh(record)

        self.assertTrue(
            record.documentation_eligible
        )

        self.assertFalse(record.news2_eligible)
        self.assertFalse(record.ai_eligible)

    def test_23_timezone_timestamp(self):

        record = self.make_record()

        self.db.add(record)
        self.db.flush()
        self.db.refresh(record)

        self.assertIsNotNone(
            record.evaluated_at.utcoffset()
        )

    def test_24_exclusion_reason_storage(self):

        reasons = {

            "ai_assessment": [
                "AI_MODEL_POPULATION_UNCONFIRMED"
            ]

        }

        record = self.make_record(

            ai_eligible=False,

            ai_model_population_confirmed=False,

            exclusion_reasons=reasons,

        )

        self.db.add(record)
        self.db.flush()
        self.db.refresh(record)

        self.assertEqual(
            record.exclusion_reasons,
            reasons,
        )

    def test_25_missing_age(self):

        self.rejected(
            age_years=None,
            calendar_days=None,
        )
