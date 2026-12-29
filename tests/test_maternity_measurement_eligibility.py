
"""Simulation-only maternity measurement eligibility tests."""

import unittest

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from pydantic import ValidationError

from app.models.maternity_catalog import (
    FETAL_CODES,
    MATERNAL_CODES,
    PREGNANCY_CONTEXT_CODES,
)

from app.schemas.maternity_observation import (
    MaternityPanelInput,
    MaternityReadingInput,
)

from app.services.maternity_measurement_eligibility import (
    DEFINITIONS,
    MaternityMeasurementError,
    validate_measurement,
    validate_measurements,
)


class MaternityMeasurementEligibilityTests(unittest.TestCase):

    def setUp(self):
        self.fetus = uuid4()

    def reading(self, **changes):
        values = {
            "code": "fetal_heart_rate",
            "unit": "/min",
            "number_value": 140,
        }

        values.update(changes)

        return MaternityReadingInput(**values)

    def panel(self, **changes):
        values = {
            "simulation_only": True,
            "subject_type": "fetal",
            "fetus_id": self.fetus,
            "recorded_by": "Synthetic reviewer",
            "setting": "Maternity",
            "readings": [self.reading()],
        }

        values.update(changes)

        return MaternityPanelInput(**values)

    def definition_reading(self, code):
        definition = DEFINITIONS[(code, 1)]

        values = {
            "code": code,
            "unit": definition.unit,
        }

        if definition.kind == "number":
            values["number_value"] = 1
        else:
            values["text_value"] = "Synthetic"

        return MaternityReadingInput(**values)

    def reject_measurement(
        self,
        reason,
        reading,
        subject="fetal",
    ):
        with self.assertRaises(
            MaternityMeasurementError
        ) as caught:
            validate_measurement(subject, reading)

        self.assertEqual(caught.exception.reason, reason)

    def test_01_catalogue_coverage(self):
        self.assertEqual(
            {code for code, revision in DEFINITIONS},
            set(FETAL_CODES)
            | set(MATERNAL_CODES)
            | set(PREGNANCY_CONTEXT_CODES),
        )

    def test_02_fetal_measurements_allowed(self):
        for code in FETAL_CODES:
            with self.subTest(code=code):
                result = validate_measurement(
                    "fetal",
                    self.definition_reading(code),
                )
                self.assertEqual(result.definition.code, code)

    def test_03_maternal_measurements_allowed(self):
        for code in MATERNAL_CODES:
            with self.subTest(code=code):
                result = validate_measurement(
                    "maternal",
                    self.definition_reading(code),
                )
                self.assertEqual(result.definition.code, code)

    def test_04_fetal_measurements_on_mother(self):
        for code in FETAL_CODES:
            with self.subTest(code=code):
                self.reject_measurement(
                    "SUBJECT_MISMATCH",
                    self.definition_reading(code),
                    "maternal",
                )

    def test_05_maternal_measurements_on_fetus(self):
        for code in MATERNAL_CODES:
            with self.subTest(code=code):
                self.reject_measurement(
                    "SUBJECT_MISMATCH",
                    self.definition_reading(code),
                )

    def test_06_context_measurements_restricted(self):
        for code in PREGNANCY_CONTEXT_CODES:
            for subject in ["maternal", "fetal"]:
                with self.subTest(code=code, subject=subject):
                    self.reject_measurement(
                        "CONTEXT_REQUIRED",
                        self.definition_reading(code),
                        subject,
                    )

    def test_07_unknown_code(self):
        self.reject_measurement(
            "UNSUPPORTED_MEASUREMENT",
            self.reading(code="unknown_measurement"),
        )

    def test_08_generic_measurement_rejected(self):
        self.reject_measurement(
            "UNSUPPORTED_MEASUREMENT",
            self.reading(code="heart_rate"),
        )

    def test_09_invalid_subject(self):
        self.reject_measurement(
            "INVALID_SUBJECT",
            self.reading(),
            "patient",
        )

    def test_10_unknown_revision(self):
        self.reject_measurement(
            "UNKNOWN_REVISION",
            self.reading(revision=999999),
        )

    def test_11_incorrect_unit(self):
        self.reject_measurement(
            "UNIT_MISMATCH",
            self.reading(unit="kg"),
        )

    def test_12_numeric_zero_preserved(self):
        result = validate_measurement(
            "fetal",
            self.reading(number_value=0),
        )

        self.assertEqual(
            result.reading.number_value,
            Decimal("0"),
        )

    def test_13_negative_value_rejected(self):
        self.reject_measurement(
            "NEGATIVE_VALUE",
            self.reading(number_value=-1),
        )

    def test_14_fractional_movement_count(self):
        self.reject_measurement(
            "WHOLE_NUMBER_REQUIRED",
            self.reading(
                code="fetal_movement_count",
                unit="1",
                number_value="2.5",
            ),
        )

    def test_15_fractional_contraction_count(self):
        self.reject_measurement(
            "WHOLE_NUMBER_REQUIRED",
            self.reading(
                code="contractions_per_ten_minutes",
                unit="1",
                number_value="1.5",
            ),
            "maternal",
        )

    def test_16_fractional_gestational_days(self):
        self.reject_measurement(
            "WHOLE_NUMBER_REQUIRED",
            self.reading(
                code="gestational_age",
                unit="d",
                number_value="100.25",
            ),
            "maternal",
        )

    def test_17_decimal_biometry_preserved(self):
        result = validate_measurement(
            "fetal",
            self.reading(
                code="fetal_femur_length",
                unit="mm",
                number_value="45.75",
            ),
        )

        self.assertEqual(
            result.reading.number_value,
            Decimal("45.75"),
        )

    def test_18_percentage_upper_boundary(self):
        validate_measurement(
            "fetal",
            self.reading(
                code="fhr_signal_loss",
                unit="%",
                number_value=100,
            ),
        )

    def test_19_percentage_lower_boundary(self):
        validate_measurement(
            "maternal",
            self.reading(
                code="cervical_effacement",
                unit="%",
                number_value=0,
            ),
        )

    def test_20_percentage_above_limit(self):
        self.reject_measurement(
            "INVALID_PERCENTAGE",
            self.reading(
                code="fhr_signal_loss",
                unit="%",
                number_value="100.01",
            ),
        )

    def test_21_negative_percentage(self):
        self.reject_measurement(
            "NEGATIVE_VALUE",
            self.reading(
                code="cervical_effacement",
                unit="%",
                number_value=-1,
            ),
            "maternal",
        )

    def test_22_boolean_number_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(number_value=True)

    def test_23_nan_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(number_value="NaN")

    def test_24_positive_infinity_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(number_value="Infinity")

    def test_25_negative_infinity_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(number_value="-Infinity")

    def test_26_text_for_numeric_measurement(self):
        self.reject_measurement(
            "NUMBER_REQUIRED",
            self.reading(
                number_value=None,
                text_value="140",
            ),
        )

    def test_27_number_for_text_measurement(self):
        self.reject_measurement(
            "TEXT_REQUIRED",
            self.reading(
                code="fetal_position",
                unit="-",
                number_value=1,
            ),
        )

    def test_28_blank_text_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(
                code="fetal_position",
                unit="-",
                number_value=None,
                text_value="   ",
            )

    def test_29_missing_reason_accepted(self):
        result = validate_measurement(
            "fetal",
            self.reading(
                number_value=None,
                missing_reason="Not measured",
            ),
        )

        self.assertEqual(
            result.reading.missing_reason,
            "Not measured",
        )

    def test_30_unexplained_missing_value(self):
        with self.assertRaises(ValidationError):
            self.reading(number_value=None)

    def test_31_blank_missing_reason(self):
        with self.assertRaises(ValidationError):
            self.reading(
                number_value=None,
                missing_reason="  ",
            )

    def test_32_value_and_missing_reason(self):
        with self.assertRaises(ValidationError):
            self.reading(missing_reason="Unavailable")

    def test_33_text_and_number(self):
        with self.assertRaises(ValidationError):
            self.reading(text_value="140")

    def test_34_missing_reason_wrong_subject(self):
        self.reject_measurement(
            "SUBJECT_MISMATCH",
            self.reading(
                number_value=None,
                missing_reason="Not observed",
            ),
            "maternal",
        )

    def test_35_missing_reason_wrong_unit(self):
        self.reject_measurement(
            "UNIT_MISMATCH",
            self.reading(
                unit="kg",
                number_value=None,
                missing_reason="Not observed",
            ),
        )

    def test_36_subject_override_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(subject_ref="Baby A")

    def test_37_fetal_id_override_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(fetus_id=uuid4())

    def test_38_patient_id_override_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(patient_id=uuid4())

    def test_39_pregnancy_id_override_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(pregnancy_id=uuid4())

    def test_40_numeric_simulation_flag_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(simulation_only=1)

    def test_41_false_simulation_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(simulation_only=False)

    def test_42_missing_fetal_id(self):
        with self.assertRaises(ValidationError):
            self.panel(fetus_id=None)

    def test_43_maternal_panel_with_fetus(self):
        with self.assertRaises(ValidationError):
            self.panel(subject_type="maternal")

    def test_44_blank_recorder(self):
        with self.assertRaises(ValidationError):
            self.panel(recorded_by="   ")

    def test_45_blank_setting(self):
        with self.assertRaises(ValidationError):
            self.panel(setting="   ")

    def test_46_empty_panel(self):
        with self.assertRaises(ValidationError):
            self.panel(readings=[])

    def test_47_duplicate_measurement(self):
        with self.assertRaises(ValidationError):
            self.panel(
                readings=[
                    self.reading(),
                    self.reading(number_value=150),
                ]
            )

    def test_48_future_observation(self):
        with self.assertRaises(ValidationError):
            self.panel(
                observed_at=(
                    datetime.now(timezone.utc)
                    + timedelta(days=1)
                )
            )

    def test_49_timezone_required(self):
        with self.assertRaises(ValidationError):
            self.panel(observed_at=datetime(2026, 1, 1))

    def test_50_historical_observation(self):
        result = validate_measurements(
            self.panel(
                observed_at=datetime(
                    2026, 1, 1,
                    tzinfo=timezone.utc,
                )
            )
        )

        self.assertEqual(len(result), 1)

    def test_51_valid_maternal_panel(self):
        result = validate_measurements(
            self.panel(
                subject_type="maternal",
                fetus_id=None,
                readings=[
                    self.definition_reading("maternal_pulse"),
                    self.definition_reading("fundal_height"),
                ],
            )
        )

        self.assertEqual(len(result), 2)

    def test_52_valid_fetal_panel(self):
        result = validate_measurements(
            self.panel(
                readings=[
                    self.reading(),
                    self.definition_reading("fetal_movement"),
                    self.definition_reading("fetal_position"),
                ]
            )
        )

        self.assertEqual(len(result), 3)

    def test_53_mixed_subject_panel_rejected(self):
        with self.assertRaises(MaternityMeasurementError):
            validate_measurements(
                self.panel(
                    readings=[
                        self.reading(),
                        self.definition_reading("maternal_pulse"),
                    ]
                )
            )

    def test_54_revision_boolean_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(revision=True)

    def test_55_unknown_input_field_rejected(self):
        with self.assertRaises(ValidationError):
            self.reading(force_eligible=True)

    def test_56_definitions_immutable(self):
        with self.assertRaises(TypeError):
            DEFINITIONS[("fetal_heart_rate", 1)] = None

    def test_57_structured_error_details(self):
        with self.assertRaises(
            MaternityMeasurementError
        ) as caught:
            validate_measurement(
                "maternal",
                self.reading(),
            )

        detail = caught.exception.detail()

        self.assertEqual(
            detail["reason"],
            "SUBJECT_MISMATCH",
        )

        self.assertEqual(
            detail["code"],
            "fetal_heart_rate",
        )

    def test_58_trimmed_recorder(self):
        panel = self.panel(
            recorded_by="  Synthetic reviewer  "
        )

        self.assertEqual(
            panel.recorded_by,
            "Synthetic reviewer",
        )

    def test_59_oversized_panel_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(
                readings=[self.reading()] * 201
            )

    def test_60_method_and_device_preserved(self):
        result = validate_measurement(
            "fetal",
            self.reading(
                method="Synthetic monitoring method",
                device="Demo device",
                notes="Fictional observation",
            ),
        )

        self.assertEqual(
            result.reading.device,
            "Demo device",
        )

        self.assertEqual(
            result.reading.notes,
            "Fictional observation",
        )
