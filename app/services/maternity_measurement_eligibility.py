
"""Maternity measurement applicability and data integrity.

This module validates measurement representation only.

Patient ownership, pregnancy status, fetal registration and
recording eligibility must be verified separately before saving.

No diagnosis, clinical thresholds, scoring or treatment decisions.
"""

from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from app.models.ward_catalog import CATALOG

from app.models.maternity_catalog import (
    MATERNITY_CODES,
    PREGNANCY_CONTEXT_CODES,
    measurement_subject,
    subject_allowed,
)

from app.schemas.maternity_observation import (
    MaternityPanelInput,
    MaternityReadingInput,
)


@dataclass(frozen=True, slots=True)
class MeasurementDefinition:
    code: str
    revision: int
    kind: str
    unit: str
    category: str
    label: str


@dataclass(frozen=True, slots=True)
class ValidatedMeasurement:
    definition: MeasurementDefinition
    reading: MaternityReadingInput


class MaternityMeasurementError(ValueError):

    def __init__(
        self,
        reason: str,
        message: str,
        code: str | None = None,
    ):
        self.reason = reason
        self.code = code
        super().__init__(message)

    def detail(self):
        return {
            "reason": self.reason,
            "code": self.code,
            "message": str(self),
        }


def build_catalogue():

    definitions = {}

    for row in CATALOG:

        if row["code"] not in MATERNITY_CODES:
            continue

        definition = MeasurementDefinition(
            code=row["code"],
            revision=row["revision"],
            kind=row["kind"],
            unit=row["unit"],
            category=row["category"],
            label=row["label"],
        )

        key = (definition.code, definition.revision)

        if key in definitions:
            raise RuntimeError(
                f"Duplicate maternity definition: {key}"
            )

        definitions[key] = definition

    available = {
        item.code for item in definitions.values()
    }

    if available != set(MATERNITY_CODES):
        raise RuntimeError(
            "Incomplete maternity measurement catalogue."
        )

    return MappingProxyType(definitions)


DEFINITIONS = build_catalogue()


INTEGER_CODES = frozenset({
    "gestational_age",
    "contractions_per_ten_minutes",
    "fetal_movement_count",
})


def reject(reason, message, code=None):
    raise MaternityMeasurementError(
        reason,
        message,
        code,
    )


def validate_numeric_value(
    definition: MeasurementDefinition,
    value: Decimal,
):

    if not value.is_finite():
        reject(
            "NON_FINITE_VALUE",
            "A finite numeric value is required.",
            definition.code,
        )

    if value < 0:
        reject(
            "NEGATIVE_VALUE",
            "This measurement cannot be negative.",
            definition.code,
        )

    if definition.unit == "%" and value > 100:
        reject(
            "INVALID_PERCENTAGE",
            "Percentage must be between 0 and 100.",
            definition.code,
        )

    if (
        definition.code in INTEGER_CODES
        and value != value.to_integral_value()
    ):
        reject(
            "WHOLE_NUMBER_REQUIRED",
            "This measurement requires a whole number.",
            definition.code,
        )


def validate_measurement(
    subject_type: str,
    reading: MaternityReadingInput,
) -> ValidatedMeasurement:

    if subject_type not in ("maternal", "fetal"):
        reject(
            "INVALID_SUBJECT",
            "Unsupported maternity observation subject.",
        )

    reading = MaternityReadingInput.model_validate(
        reading
    )

    code = reading.code

    if code not in MATERNITY_CODES:
        reject(
            "UNSUPPORTED_MEASUREMENT",
            "Measurement is not enabled for maternity recording.",
            code,
        )

    if code in PREGNANCY_CONTEXT_CODES:
        reject(
            "CONTEXT_REQUIRED",
            "This measurement requires additional "
            "pregnancy context before recording.",
            code,
        )

    if not subject_allowed(code, subject_type):

        expected = measurement_subject(code)

        reject(
            "SUBJECT_MISMATCH",
            f"This measurement requires a {expected} subject.",
            code,
        )

    definition = DEFINITIONS.get(
        (code, reading.revision)
    )

    if definition is None:
        reject(
            "UNKNOWN_REVISION",
            "Unsupported measurement revision.",
            code,
        )

    if reading.unit != definition.unit:
        reject(
            "UNIT_MISMATCH",
            f"Expected catalogue unit {definition.unit}.",
            code,
        )

    if reading.missing_reason is not None:
        return ValidatedMeasurement(
            definition=definition,
            reading=reading,
        )

    if definition.kind == "number":

        if reading.number_value is None:
            reject(
                "NUMBER_REQUIRED",
                "A numeric measurement is required.",
                code,
            )

        validate_numeric_value(
            definition,
            reading.number_value,
        )

    elif definition.kind == "text":

        if reading.text_value is None:
            reject(
                "TEXT_REQUIRED",
                "A text measurement is required.",
                code,
            )

    else:
        reject(
            "UNSUPPORTED_KIND",
            "Unsupported measurement type.",
            code,
        )

    return ValidatedMeasurement(
        definition=definition,
        reading=reading,
    )


def validate_measurements(
    panel: MaternityPanelInput,
) -> tuple[ValidatedMeasurement, ...]:

    panel = MaternityPanelInput.model_validate(panel)

    return tuple(
        validate_measurement(
            panel.subject_type,
            reading,
        )
        for reading in panel.readings
    )
