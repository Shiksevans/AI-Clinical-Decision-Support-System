
"""Simulation-only maternal and fetal recording eligibility.

This service validates the requested observation against persisted
patient, pregnancy and fetal identities.

The caller owns the transaction. No records are committed here.
Historical retrieval uses a separate read pathway.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Patient,
    PregnancyEpisode,
    PregnancyFetus,
)

from app.schemas.maternity_observation import (
    MaternityPanelInput,
)

from app.services.maternity_measurement_eligibility import (
    ValidatedMeasurement,
    validate_measurements,
)


# Simulation facility calendar, East Africa Time.
FACILITY_TIMEZONE = timezone(timedelta(hours=3))


@dataclass(frozen=True, slots=True)
class MaternityRecordingContext:

    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None
    subject_type: str
    observed_at: datetime
    observation_date: date
    simulation_only: bool

    measurements: tuple[ValidatedMeasurement, ...]


class MaternityRecordingError(ValueError):

    def __init__(
        self,
        reason: str,
        message: str,
        status_code: int = 422,
    ):
        self.reason = reason
        self.status_code = status_code
        super().__init__(message)

    def detail(self):
        return {
            "reason": self.reason,
            "message": str(self),
        }


def reject(reason, message, status_code=422):
    raise MaternityRecordingError(
        reason,
        message,
        status_code,
    )


def facility_day(value: datetime) -> date:

    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        reject(
            "TIMEZONE_REQUIRED",
            "A timezone-aware timestamp is required.",
        )

    return value.astimezone(FACILITY_TIMEZONE).date()


def check_patient(patient, day: date):

    if patient is None:
        reject(
            "PATIENT_NOT_FOUND",
            "Patient not found.",
            404,
        )

    if patient["is_active"] is not True:
        reject(
            "PATIENT_INACTIVE",
            "The patient is inactive.",
            409,
        )

    birth = patient["date_of_birth"]

    if type(birth) is not date:
        reject(
            "PATIENT_BIRTH_DATE_UNAVAILABLE",
            "A valid patient birth date is required.",
            409,
        )

    if day < birth:
        reject(
            "OBSERVATION_BEFORE_BIRTH",
            "Observation precedes the patient birth date.",
        )


def registration_time(value):

    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        reject(
            "REGISTRATION_TIME_UNAVAILABLE",
            "Historical attribution cannot be verified.",
            409,
        )

    return value.astimezone(timezone.utc)


def check_episode(
    episode,
    patient_id: UUID,
    observed_at: datetime,
    day: date,
):

    if (
        episode is None
        or episode["patient_id"] != patient_id
    ):
        reject(
            "PREGNANCY_NOT_FOUND",
            "Pregnancy not found for this patient.",
            404,
        )

    if episode["simulation_only"] is not True:
        reject(
            "PREGNANCY_NOT_SIMULATION",
            "Only simulation pregnancy episodes are supported.",
            409,
        )

    if episode["status"] != "active":
        reject(
            "PREGNANCY_NOT_ACTIVE",
            "New observations require an active pregnancy.",
            409,
        )

    if episode["pregnancy_end_date"] is not None:
        reject(
            "PREGNANCY_END_CONFLICT",
            "An active pregnancy cannot have an end date.",
            409,
        )

    start = episode["last_menstrual_period"]

    if start is not None:

        if type(start) is not date:
            reject(
                "INVALID_PREGNANCY_DATE",
                "The pregnancy date cannot be verified.",
                409,
            )

        if day < start:
            reject(
                "OBSERVATION_BEFORE_PREGNANCY",
                "Observation precedes the recorded "
                "last menstrual period.",
            )

    elif observed_at < registration_time(
        episode["created_at"]
    ):
        reject(
            "PREGNANCY_HISTORY_UNCONFIRMED",
            "An observation before episode registration "
            "requires a documented historical date boundary.",
            409,
        )


def check_fetus(
    fetus,
    pregnancy_id: UUID,
    requested_id: UUID,
    observed_at: datetime,
    day: date,
):

    if (
        fetus is None
        or fetus["id"] != requested_id
        or fetus["pregnancy_id"] != pregnancy_id
    ):
        reject(
            "FETUS_NOT_FOUND",
            "Fetal identity not found for this pregnancy.",
            404,
        )

    if fetus["simulation_only"] is not True:
        reject(
            "FETUS_NOT_SIMULATION",
            "Only simulation fetal identities are supported.",
            409,
        )

    if fetus["status"] != "active":
        reject(
            "FETUS_NOT_ACTIVE",
            "New observations require an active fetal identity.",
            409,
        )

    identified = fetus["identified_on"]

    if identified is not None:

        if type(identified) is not date:
            reject(
                "INVALID_IDENTIFICATION_DATE",
                "The fetal identification date is invalid.",
                409,
            )

        if day < identified:
            reject(
                "OBSERVATION_BEFORE_IDENTIFICATION",
                "Observation precedes the recorded "
                "fetal identification date.",
            )

    elif observed_at < registration_time(
        fetus["created_at"]
    ):
        reject(
            "FETAL_HISTORY_UNCONFIRMED",
            "An observation before fetal registration "
            "requires a documented identification date.",
            409,
        )


def validate_recording(
    db: Session,
    patient_id: UUID,
    pregnancy_id: UUID,
    panel: MaternityPanelInput,
) -> MaternityRecordingContext:

    if not isinstance(patient_id, UUID):
        reject(
            "INVALID_PATIENT_ID",
            "A patient UUID is required.",
        )

    if not isinstance(pregnancy_id, UUID):
        reject(
            "INVALID_PREGNANCY_ID",
            "A pregnancy UUID is required.",
        )

    panel = MaternityPanelInput.model_validate(panel)

    measurements = validate_measurements(panel)

    observed = panel.observed_at.astimezone(timezone.utc)

    if observed > datetime.now(timezone.utc):
        reject(
            "FUTURE_OBSERVATION",
            "Observation time cannot be in the future.",
        )

    day = facility_day(observed)

    patients = Patient.__table__
    episodes = PregnancyEpisode.__table__
    fetuses = PregnancyFetus.__table__

    with db.no_autoflush:

        patient = db.execute(
            select(
                patients.c.id,
                patients.c.is_active,
                patients.c.date_of_birth,
            )
            .where(patients.c.id == patient_id)
            .with_for_update()
        ).mappings().one_or_none()

        check_patient(patient, day)

        episode = db.execute(
            select(
                episodes.c.id,
                episodes.c.patient_id,
                episodes.c.status,
                episodes.c.simulation_only,
                episodes.c.last_menstrual_period,
                episodes.c.pregnancy_end_date,
                episodes.c.created_at,
            )
            .where(
                episodes.c.id == pregnancy_id,
                episodes.c.patient_id == patient_id,
            )
            .with_for_update()
        ).mappings().one_or_none()

        check_episode(
            episode,
            patient_id,
            observed,
            day,
        )

        if panel.subject_type == "fetal":

            if panel.fetus_id is None:
                reject(
                    "FETAL_ID_REQUIRED",
                    "A registered fetal identity is required.",
                )

            fetus = db.execute(
                select(
                    fetuses.c.id,
                    fetuses.c.pregnancy_id,
                    fetuses.c.status,
                    fetuses.c.simulation_only,
                    fetuses.c.identified_on,
                    fetuses.c.created_at,
                )
                .where(
                    fetuses.c.id == panel.fetus_id,
                    fetuses.c.pregnancy_id == pregnancy_id,
                )
                .with_for_update()
            ).mappings().one_or_none()

            check_fetus(
                fetus,
                pregnancy_id,
                panel.fetus_id,
                observed,
                day,
            )

    return MaternityRecordingContext(
        patient_id=patient_id,
        pregnancy_id=pregnancy_id,
        fetus_id=panel.fetus_id,
        subject_type=panel.subject_type,
        observed_at=observed,
        observation_date=day,
        simulation_only=True,
        measurements=measurements,
    )
