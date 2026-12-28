from functools import lru_cache
from math import ceil
from fastapi import HTTPException
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ClinicalObservation,
    Patient,
)

from app.schemas.observation import ObservationCreate, GeneratedAI
from app.ml.runtime import ModelUnavailable, load_resources
from app.ml.train import DATA
from app.services.ai_assessment import assess_observation


from app.services.alert_engine import (
    generate_observation_alerts,
)

from app.services.news2_assessment import (
    create_news2_assessment,
)


@lru_cache(maxsize=1)
def observation_resources():
    return load_resources(DATA)


class ObservationPatientNotFoundError(Exception):
    """Patient does not exist."""


class InactivePatientError(Exception):
    """Patient is inactive."""


class ObservationNotFoundError(Exception):
    """Observation does not exist."""


def require_patient(
    db: Session,
    patient_id: UUID,
    lock: bool = False,
) -> Patient:
    """Retrieve and validate a patient record."""

    statement = select(Patient).where(
        Patient.id == patient_id
    )

    if lock:

        statement = (
            statement
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    patient = db.scalar(statement)

    if patient is None:
        raise ObservationPatientNotFoundError(
            "Patient not found."
        )

    return patient


def create_observation(
    db: Session,
    patient_id: UUID,
    observation_data: ObservationCreate,
) -> ClinicalObservation:
    """
    Record clinical measurements, generate alerts
    and calculate eligible NEWS2 assessments.
    """

    try:

        patient = require_patient(
            db,
            patient_id,
            lock=True,
        )

        if not patient.is_active:
            raise InactivePatientError(
                "Cannot record observations "
                "for an inactive patient."
            )

        # Exclude evaluation settings from observation data.
        evaluation_fields = {
            "eligible_adult_demo",
            "calculate_news2",
            "calculate_ai",
            "pregnant",
            "oxygen_scale",
            "scale2_confirmed",
        }

        observation = ClinicalObservation(
            patient_id=patient_id,
            **observation_data.model_dump(
                exclude=evaluation_fields
            ),
        )

        db.add(observation)
        db.flush()

        # Generate individual clinical alerts.
        if observation_data.eligible_adult_demo:

            generate_observation_alerts(
                db=db,
                observation=observation,
                patient=patient,
                eligible_adult=True,
            )

        # Calculate NEWS2 assessment.
        if observation_data.calculate_news2:

            create_news2_assessment(
                db=db,
                observation=observation,
                patient=patient,
                pregnant=observation_data.pregnant,
                oxygen_scale=observation_data.oxygen_scale,
                scale2_confirmed=(
                    observation_data.scale2_confirmed
                ),
            )

        if observation_data.calculate_ai:
            try:
                bundle, reference = observation_resources()
            except ModelUnavailable as exc:
                raise HTTPException(503, "AI unavailable. Observation was not saved.") from exc

            assessment = assess_observation(db, observation.id, bundle, reference)
            if assessment is None:
                raise RuntimeError("New observation could not be assessed.")
            observation.generated_ai_assessment = GeneratedAI.model_validate(assessment)

        # Save observations, alerts and assessments together.
        db.commit()
        db.refresh(observation)

        return observation

    except Exception:

        db.rollback()
        raise


def get_observation_by_id(
    db: Session,
    observation_id: UUID,
) -> ClinicalObservation:
    """Retrieve an individual clinical observation."""

    observation = db.get(
        ClinicalObservation,
        observation_id,
    )

    if observation is None:
        raise ObservationNotFoundError(
            "Observation not found."
        )

    return observation


def get_patient_observations(
    db: Session,
    patient_id: UUID,
    page: int = 1,
    limit: int = 10,
) -> dict:
    """Retrieve paginated clinical observation history."""

    require_patient(db, patient_id)

    condition = (
        ClinicalObservation.patient_id == patient_id
    )

    count_statement = (
        select(func.count())
        .select_from(ClinicalObservation)
        .where(condition)
    )

    total = db.scalar(count_statement) or 0

    offset = (page - 1) * limit

    total_pages = ceil(total / limit)

    statement = (
        select(ClinicalObservation)
        .where(condition)
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    observations = db.scalars(statement).all()

    return {
        "patient_id": patient_id,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
        "observations": observations,
    }


def get_latest_observation(
    db: Session,
    patient_id: UUID,
) -> ClinicalObservation:
    """Retrieve the latest recorded clinical observation."""

    require_patient(db, patient_id)

    statement = (
        select(ClinicalObservation)
        .where(
            ClinicalObservation.patient_id
            == patient_id
        )
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .limit(1)
    )

    observation = db.scalar(statement)

    if observation is None:
        raise ObservationNotFoundError(
            "No observations recorded for this patient."
        )

    return observation


def get_observation_trends(
    db: Session,
    patient_id: UUID,
    limit: int = 50,
) -> dict:
    """
    Retrieve clinical observation trends
    in chronological order.
    """

    require_patient(db, patient_id)

    statement = (
        select(ClinicalObservation)
        .where(
            ClinicalObservation.patient_id
            == patient_id
        )
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .limit(limit)
    )

    readings = list(db.scalars(statement).all())

    # Arrange readings from oldest to newest.
    readings.reverse()

    return {
        "patient_id": patient_id,
        "total": len(readings),
        "trends": readings,
    }
