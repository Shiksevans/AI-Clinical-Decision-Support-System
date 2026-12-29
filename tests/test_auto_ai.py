"""Opt-in AI during synthetic observation recording."""
from datetime import date
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.ml.dataset import FEATURES, generate
from app.ml.runtime import ModelUnavailable
from app.ml.train import train
from app.models import Patient, ClinicalObservation, AIAssessment
from app.schemas.observation import ObservationCreate, ObservationResponse
from app.services import observation as service


class AutoAITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = generate(rows=10000, seed=42)
        model, _ = train(df)
        cls.resources = (
            dict(model=model, features=FEATURES, version="1.1.0", threshold=0.55),
            df.loc[df["split"] == "train", FEATURES].median().to_dict(),
        )

    def setUp(self):
        conn = self.enterContext(engine.connect())
        tx = conn.begin()
        self.addCleanup(lambda: tx.rollback() if tx.is_active else None)
        self.db = self.enterContext(Session(bind=conn, join_transaction_mode="rollback_only"))
        p = Patient(medical_record_number="MRN-" + uuid4().hex[:14].upper(),
                    first_name="Test", last_name="Synthetic", sex="Male",
                    blood_group="O+", is_active=True, date_of_birth=date(1990, 5, 15))
        self.db.add(p)
        self.db.flush()
        self.pid = p.id
        self.data = dict(heart_rate=109, respiratory_rate=26, oxygen_saturation=90,
                         systolic_bp=131, diastolic_bp=88, temperature_c=36.8,
                         supplemental_oxygen=False, consciousness="A")
        self.loader = self.enterContext(patch.object(
            service, "observation_resources", return_value=self.resources))

    def record(self, **options):
        payload = ObservationCreate(**self.data, **options)
        return service.create_observation(self.db, self.pid, payload)

    def test_default_skips_ai(self):
        row = self.record()
        self.loader.assert_not_called()
        self.assertIsNone(self.db.scalar(select(AIAssessment).where(
            AIAssessment.observation_id == row.id)))

    def test_requires_eligibility(self):
        with self.assertRaises(ValidationError):
            self.record(calculate_ai=True)

    def test_strict_option(self):
        with self.assertRaises(ValidationError):
            self.record(calculate_ai="true", eligible_adult_demo=True)

    def test_snapshot_default(self):

        row = self.record()

        self.assertFalse(
            row.scoring_at_creation["alerts_evaluated"]
        )

        self.assertTrue(
            row.scoring_at_creation["exclusions"]["news2"]
        )

    def test_child_documentation(self):

        patient = self.db.get(Patient, self.pid)

        patient.date_of_birth = date(
            date.today().year - 5,
            1,
            1,
        )

        row = self.record()

        self.assertIn(
            "OUTSIDE_ADULT_DEMO_AGE",
            row.scoring_at_creation[
                "exclusions"
            ]["ai_assessment"],
        )

        self.loader.assert_not_called()

    def test_unknown_context(self):

        row = self.record(
            eligible_adult_demo=True,
            calculate_ai=True,
        )

        self.assertFalse(
            row.scoring_at_creation["ai_generated"]
        )

        self.loader.assert_not_called()

    def test_postpartum_blocks_scoring(self):

        row = self.record(

            eligible_adult_demo=True,

            pregnant=False,

            postpartum=True,

            setting="General ward",

            calculate_news2=True,

            oxygen_scale=1,

            calculate_ai=True,

        )

        for key in (
            "alerts_evaluated",
            "news2_generated",
            "ai_generated",
        ):

            self.assertFalse(
                row.scoring_at_creation[key]
            )

        self.loader.assert_not_called()

    def test_unsupported_setting(self):

        row = self.record(

            eligible_adult_demo=True,

            pregnant=False,

            postpartum=False,

            setting="Neonatal",

            calculate_ai=True,

        )

        self.assertFalse(
            row.scoring_at_creation["alerts_evaluated"]
        )

        self.loader.assert_not_called()

    @patch.object(
        service,
        "APPROVED_AI_VERSIONS",
        frozenset({"other"}),
    )
    def test_version_mismatch(self):

        row = self.record(

            eligible_adult_demo=True,

            pregnant=False,

            postpartum=False,

            setting="General ward",

            calculate_ai=True,

        )

        self.loader.assert_called_once()

        self.assertFalse(
            row.scoring_at_creation["ai_generated"]
        )

    @patch.object(
        service,
        "APPROVED_AI_VERSIONS",
        frozenset({"1.1.0"}),
    )
    def test_combined_response(self):
        row = self.record(calculate_ai=True, eligible_adult_demo=True,
                          calculate_news2=True, pregnant=False, oxygen_scale=1,
                          postpartum=False, setting="General ward")
        summary = ObservationResponse.model_validate(row).generated_ai_assessment
        saved = self.db.get(AIAssessment, summary.id)
        self.assertEqual(saved.observation_id, row.id)
        self.assertEqual(saved.flagged, summary.flagged)
        self.assertEqual(len(saved.feature_effects), 6)

    @patch.object(
        service,
        "APPROVED_AI_VERSIONS",
        frozenset({"1.1.0"}),
    )
    def test_unavailable_rolls_back(self):
        self.loader.side_effect = ModelUnavailable("missing")
        with self.assertRaises(HTTPException) as error:
            self.record(
                calculate_ai=True,
                eligible_adult_demo=True,
                pregnant=False,
                postpartum=False,
                setting="General ward",
            )
        self.assertEqual(error.exception.status_code, 503)
        self.assertIsNone(self.db.scalar(select(ClinicalObservation).where(
            ClinicalObservation.patient_id == self.pid)))
