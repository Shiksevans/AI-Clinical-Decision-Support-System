from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ClinicalObservation,
    NEWS2Assessment,
    Patient,
)

from app.services.alert_engine import (
    AlertEligibilityError,
    calculate_age_on_date,
)

from app.services.news2 import score_demo


SCORING_VERSION = "NEWS2-DEMO-1.0"


def create_news2_assessment(
    db: Session,
    observation: ClinicalObservation,
    patient: Patient,
    *,
    pregnant: bool,
    oxygen_scale: int,
    scale2_confirmed: bool = False,
) -> NEWS2Assessment:
    """
    Calculate and stage a synthetic NEWS2 assessment.

    The calling service controls the transaction.
    """

    if observation.id is None:
        raise ValueError(
            "Observation must be saved before scoring."
        )

    if observation.patient_id != patient.id:
        raise ValueError(
            "Observation and patient do not match."
        )

    age = calculate_age_on_date(
        patient.date_of_birth,
        observation.recorded_at.date(),
    )

    readings = {
        "heart_rate": observation.heart_rate,
        "respiratory_rate": observation.respiratory_rate,
        "oxygen_saturation": observation.oxygen_saturation,
        "systolic_bp": observation.systolic_bp,
        "temperature_c": observation.temperature_c,
        "supplemental_oxygen": (
            observation.supplemental_oxygen
        ),
        "consciousness": observation.consciousness,
    }

    try:
        result = score_demo(
            readings,
            age=age,
            pregnant=pregnant,
            scale=oxygen_scale,
            scale2_confirmed=scale2_confirmed,
        )

    except ValueError as error:
        raise AlertEligibilityError(
            str(error)
        ) from error

    existing = db.scalar(
        select(NEWS2Assessment).where(
            NEWS2Assessment.observation_id
            == observation.id,

            NEWS2Assessment.scoring_version
            == SCORING_VERSION,
        )
    )

    if existing is not None:

        if (
            existing.oxygen_scale != oxygen_scale
            or existing.scale2_confirmed != scale2_confirmed
            or existing.component_scores != result["points"]
        ):
            raise AlertEligibilityError(
                "An assessment with different scoring "
                "inputs already exists for this version."
            )

        return existing

    points = result["points"]

    assessment = NEWS2Assessment(
        observation_id=observation.id,

        scoring_version=SCORING_VERSION,

        oxygen_scale=oxygen_scale,

        scale2_confirmed=scale2_confirmed,

        age_at_assessment=age,

        heart_rate_score=points["heart_rate"],

        respiratory_rate_score=(
            points["respiratory_rate"]
        ),

        oxygen_saturation_score=(
            points["oxygen_saturation"]
        ),

        supplemental_oxygen_score=(
            points["supplemental_oxygen"]
        ),

        systolic_bp_score=points["systolic_bp"],

        temperature_score=points["temperature_c"],

        consciousness_score=points["consciousness"],
    )

    db.add(assessment)
    db.flush()
    db.refresh(assessment)

    # Verify PostgreSQL and Python calculations agree.
    if assessment.total_score != result["total"]:
        raise RuntimeError(
            "NEWS2 aggregate score mismatch."
        )

    return assessment


def get_assessment_by_observation(
    db: Session,
    observation_id: UUID,
) -> NEWS2Assessment | None:
    """Retrieve the current-version assessment."""

    statement = (
        select(NEWS2Assessment)
        .where(
            NEWS2Assessment.observation_id
            == observation_id,

            NEWS2Assessment.scoring_version
            == SCORING_VERSION,
        )
    )

    return db.scalar(statement)


def get_latest_assessment(
    db: Session,
    patient_id: UUID,
) -> NEWS2Assessment | None:
    """Retrieve the latest assessed observation."""

    statement = (
        select(NEWS2Assessment)
        .join(
            ClinicalObservation,
            NEWS2Assessment.observation_id
            == ClinicalObservation.id,
        )
        .where(
            ClinicalObservation.patient_id
            == patient_id,

            NEWS2Assessment.scoring_version
            == SCORING_VERSION,
        )
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .limit(1)
    )

    return db.scalar(statement)


def get_assessment_history(
    db: Session,
    patient_id: UUID,
    limit: int = 50,
) -> list[NEWS2Assessment]:
    """Retrieve historical NEWS2 assessments."""

    statement = (
        select(NEWS2Assessment)
        .join(
            ClinicalObservation,
            NEWS2Assessment.observation_id
            == ClinicalObservation.id,
        )
        .where(
            ClinicalObservation.patient_id
            == patient_id,

            NEWS2Assessment.scoring_version
            == SCORING_VERSION,
        )
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .limit(limit)
    )

    return list(db.scalars(statement).all())