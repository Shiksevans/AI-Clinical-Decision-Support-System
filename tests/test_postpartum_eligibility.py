"""Postpartum eligibility boundary tests."""

import unittest

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.postpartum_eligibility import (
    POSTPARTUM_CODES,
    validate_postpartum_boundary,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingError,
)


class PostpartumEligibilityTests(unittest.TestCase):

    def setUp(self):
        self.patient = uuid4()
        self.pregnancy = uuid4()

        self.now = datetime(
            2026, 1, 1, 12, 0,
            tzinfo=timezone.utc,
        )

        self.completed = self.now - timedelta(hours=2)

        self.delivery = {
            "patient_id": self.patient,
            "pregnancy_id": self.pregnancy,
            "simulation_only": True,
            "status": "completed",
            "completed_at": self.completed,
        }

    def validate(self, **changes):
        args = {
            "delivery": self.delivery,
            "patient_id": self.patient,
            "pregnancy_id": self.pregnancy,
            "observed_at": self.now,
            "subject_type": "maternal",
            "fetus_id": None,
            "measurement_codes": ["maternal_pulse"],
            "simulation_only": True,
            "now": self.now,
        }

        args.update(changes)

        return validate_postpartum_boundary(**args)

    def rejected(self, reason, **changes):
        with self.assertRaises(MaternityRecordingError) as ctx:
            self.validate(**changes)

        self.assertEqual(ctx.exception.reason, reason)

    def test_valid_observation(self):
        self.assertEqual(self.validate(), self.now)

    def test_all_four_measurements(self):
        self.assertEqual(
            self.validate(measurement_codes=POSTPARTUM_CODES),
            self.now,
        )

    def test_exact_completion_boundary(self):
        self.assertEqual(
            self.validate(observed_at=self.completed),
            self.completed,
        )

    def test_before_completion(self):
        self.rejected(
            "BEFORE_DELIVERY_COMPLETION",
            observed_at=self.completed - timedelta(seconds=1),
        )

    def test_future_observation(self):
        self.rejected(
            "FUTURE_OBSERVATION",
            observed_at=self.now + timedelta(seconds=1),
        )

    def test_wrong_patient(self):
        self.rejected("DELIVERY_NOT_FOUND", patient_id=uuid4())

    def test_wrong_pregnancy(self):
        self.rejected("DELIVERY_NOT_FOUND", pregnancy_id=uuid4())

    def test_missing_delivery(self):
        self.rejected("DELIVERY_NOT_FOUND", delivery=None)

    def test_draft_delivery(self):
        self.delivery["status"] = "draft"
        self.rejected("DELIVERY_NOT_COMPLETED")

    def test_in_progress_delivery(self):
        self.delivery["status"] = "in_progress"
        self.rejected("DELIVERY_NOT_COMPLETED")

    def test_invalidated_delivery(self):
        self.delivery["status"] = "entered_in_error"
        self.rejected("DELIVERY_NOT_COMPLETED")

    def test_missing_completion_timestamp(self):
        self.delivery["completed_at"] = None
        self.rejected("DELIVERY_NOT_COMPLETED")

    def test_fetal_subject(self):
        self.rejected(
            "POSTPARTUM_MATERNAL_ONLY",
            subject_type="fetal",
        )

    def test_maternal_with_fetal_identity(self):
        self.rejected(
            "POSTPARTUM_MATERNAL_ONLY",
            fetus_id=uuid4(),
        )

    def test_non_simulation_request(self):
        self.rejected(
            "SIMULATION_REQUIRED",
            simulation_only=False,
        )

    def test_non_simulation_delivery(self):
        self.delivery["simulation_only"] = False
        self.rejected("DELIVERY_NOT_SIMULATION")

    def test_fetal_measurement_rejected(self):
        self.rejected(
            "UNSUPPORTED_POSTPARTUM_MEASUREMENT",
            measurement_codes=["fetal_heart_rate"],
        )

    def test_labour_measurement_rejected(self):
        self.rejected(
            "UNSUPPORTED_POSTPARTUM_MEASUREMENT",
            measurement_codes=["cervical_dilation"],
        )

    def test_unknown_measurement_rejected(self):
        self.rejected(
            "UNSUPPORTED_POSTPARTUM_MEASUREMENT",
            measurement_codes=["unknown"],
        )

    def test_empty_measurements_rejected(self):
        self.rejected(
            "POSTPARTUM_MEASUREMENT_REQUIRED",
            measurement_codes=[],
        )

    def test_duplicate_measurements_rejected(self):
        self.rejected(
            "DUPLICATE_POSTPARTUM_MEASUREMENT",
            measurement_codes=[
                "maternal_pulse",
                "maternal_pulse",
            ],
        )

    def test_naive_observation_rejected(self):
        self.rejected(
            "TIMEZONE_REQUIRED",
            observed_at=self.now.replace(tzinfo=None),
        )

    def test_naive_completion_rejected(self):
        self.delivery["completed_at"] = (
            self.completed.replace(tzinfo=None)
        )

        self.rejected("TIMEZONE_REQUIRED")

    def test_east_africa_timestamp(self):
        eat = timezone(timedelta(hours=3))

        self.assertEqual(
            self.validate(observed_at=self.now.astimezone(eat)),
            self.now,
        )


if __name__ == "__main__":
    unittest.main()