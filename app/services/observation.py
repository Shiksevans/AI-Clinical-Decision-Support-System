from functools import lru_cache

from app.services.assessment_context import (
    create_assessment_context,
    AssessmentContextError,
)

from app.services.eligibility import (
    AssessmentContext,
    evaluate_eligibility,
)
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


# Synthetic model versions require explicit approval.
# Empty until model population applicability is established.

APPROVED_AI_VERSIONS: frozenset[str] = frozenset()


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
            "postpartum",
            "setting",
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

        # Evaluate population at the recording date.

        req = observation_data

        day = observation.recorded_at.date()

        supported = (
            None
            if req.setting is None
            else req.setting == "General ward"
        )

        options = dict(

            eligible_adult_demo=(
                req.eligible_adult_demo
            ),

            pregnant=req.pregnant,

            postpartum=req.postpartum,

            supported_setting=supported,

            observation_date=day,

        )

        # Check population before loading any AI model.

        candidate = evaluate_eligibility(

            AssessmentContext(

                date_of_birth=patient.date_of_birth,

                patient_active=patient.is_active,

                ai_model_population_confirmed=True,

                **options,

            )

        )

        if (
            req.eligible_adult_demo
            and candidate.age_years is not None
            and candidate.age_years < 18
        ):

            raise HTTPException(

                status_code=422,

                detail=(
                    "Remove adult eligibility to "
                    "record this observation."
                ),

            )

        model = None

        if (
            req.calculate_ai
            and candidate.ai_assessment.eligible
            and APPROVED_AI_VERSIONS
        ):

            try:

                model = observation_resources()

            except ModelUnavailable as exc:

                raise HTTPException(

                    status_code=503,

                    detail=(
                        "AI unavailable. "
                        "Observation was not saved."
                    ),

                ) from exc

        approved = (

            model is not None

            and model[0]["version"]
            in APPROVED_AI_VERSIONS

        )

        # Save the assessment context in the same transaction.

        try:

            snapshot = create_assessment_context(

                db,

                observation=observation,

                patient=patient,

                setting=req.setting,

                ai_model_population_confirmed=approved,

                **options,

            )

        except AssessmentContextError as exc:

            raise HTTPException(

                status_code=422,

                detail=str(exc),

            ) from exc


        # Generate individual clinical alerts.
        if snapshot.adult_alerts_eligible:

            generate_observation_alerts(
                db=db,
                observation=observation,
                patient=patient,
                eligible_adult=True,
            )

        # Calculate NEWS2 assessment.
        if req.calculate_news2 and snapshot.news2_eligible:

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

        if req.calculate_ai and snapshot.ai_eligible:

            if model is None:

                raise RuntimeError(
                    "Missing approved AI model."
                )

            bundle, reference = model

            assessment = assess_observation(db, observation.id, bundle, reference)
            if assessment is None:
                raise RuntimeError("New observation could not be assessed.")
            observation.generated_ai_assessment = GeneratedAI.model_validate(assessment)

        observation.scoring_at_creation = {

            "context_id": str(snapshot.id),

            "policy": snapshot.policy_version,

            "population": snapshot.population,

            "age_years": snapshot.age_years,

            "calendar_days": snapshot.calendar_days,

            "alerts_evaluated": (
                snapshot.adult_alerts_eligible
            ),

            "news2_generated": (

                req.calculate_news2
                and snapshot.news2_eligible

            ),

            "ai_generated": (

                req.calculate_ai
                and snapshot.ai_eligible

            ),

            "exclusions": snapshot.exclusion_reasons,

        }

        # Save observations, alerts and assessments together.
        db.commit()
        db.refresh(observation)

        return observation

    except Exception:

        db.rollback()
        raise



def attach_historical_assessments(
    db: Session,
    observations: list[ClinicalObservation],
) -> None:
    """Attach saved evidence without recalculating eligibility."""

    from app.models import (
        AssessmentContextRecord,
        ClinicalAlert,
        NEWS2Assessment,
        AIAssessment,
    )

    if not observations:
        return

    observation_ids = [
        observation.id
        for observation in observations
    ]

    snapshots = db.scalars(
        select(AssessmentContextRecord).where(
            AssessmentContextRecord.observation_id.in_(
                observation_ids
            )
        )
    ).all()

    contexts = {
        snapshot.observation_id: snapshot
        for snapshot in snapshots
    }

    if len(contexts) != len(snapshots):
        raise RuntimeError(
            "Duplicate assessment contexts detected."
        )

    news2_ids = set(
        db.scalars(
            select(
                NEWS2Assessment.observation_id
            ).where(
                NEWS2Assessment.observation_id.in_(
                    observation_ids
                )
            )
        ).all()
    )

    ai_ids = set(
        db.scalars(
            select(
                AIAssessment.observation_id
            ).where(
                AIAssessment.observation_id.in_(
                    observation_ids
                )
            )
        ).all()
    )

    alert_counts = dict(
        db.execute(
            select(
                ClinicalAlert.observation_id,
                func.count(),
            )
            .where(
                ClinicalAlert.observation_id.in_(
                    observation_ids
                )
            )
            .group_by(
                ClinicalAlert.observation_id
            )
        ).all()
    )

    for observation in observations:

        oid = observation.id

        observation.historical_assessment = {
            "context": contexts.get(oid),
            "news2_saved": oid in news2_ids,
            "ai_saved": oid in ai_ids,
            "saved_alert_count": alert_counts.get(
                oid, 0
            ),
        }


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

    attach_historical_assessments(db, [observation])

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

    attach_historical_assessments(
        db,
        list(observations),
    )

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

    attach_historical_assessments(db, [observation])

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
