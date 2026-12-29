"""Persist one synthetic assessment per observation and model version."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.dataset import FEATURES
from app.ml.explain import explain
from app.models import AIAssessment, ClinicalObservation


from fastapi import HTTPException

from app.models import (
    Patient,
    AssessmentContextRecord,
)

from app.services.eligibility import (
    POLICY_VERSION,
    calendar_age,
)


def require_ai_context(
    db,
    obs,
    version=None,
):

    """Verify stored context before new AI inference."""

    from app.services import observation as policy

    def deny(reason):

        raise HTTPException(
            status_code=409,
            detail={
                "code": reason,
                "inference": "withheld",
            },
        )

    ctx = db.scalar(

        select(AssessmentContextRecord)

        .where(
            AssessmentContextRecord.observation_id
            == obs.id
        )

        .execution_options(
            populate_existing=True
        )

        .with_for_update()

    )

    if ctx is None:

        deny("ASSESSMENT_CONTEXT_MISSING")


    patient = db.scalar(

        select(Patient)

        .where(
            Patient.id == obs.patient_id
        )

        .execution_options(
            populate_existing=True
        )

        .with_for_update()

    )


    if (
        patient is None
        or not patient.is_active
        or not ctx.patient_active
    ):

        deny("PATIENT_INACTIVE")


    birth = ctx.date_of_birth

    if (
        not birth
        or birth != patient.date_of_birth
        or birth > ctx.observation_date
    ):

        deny("BIRTH_CONTEXT_MISMATCH")


    years = calendar_age(
        birth,
        ctx.observation_date,
    )


    if (
        years < 18
        or years != ctx.age_years
        or ctx.population != "adult_demo_age"
        or ctx.calendar_days
        != (ctx.observation_date-birth).days
    ):

        deny("AGE_CONTEXT_UNSUPPORTED")


    if (
        ctx.policy_version != POLICY_VERSION
        or not ctx.simulation_only
    ):

        deny("POLICY_MISMATCH")


    if (
        not ctx.documentation_eligible
        or not ctx.eligible_adult_demo
        or ctx.pregnant is not False
        or ctx.postpartum is not False
        or ctx.setting != "General ward"
        or ctx.supported_setting is not True
    ):

        deny("UNSUPPORTED_CONTEXT")


    if (
        not ctx.ai_eligible
        or not ctx.ai_model_population_confirmed
        or not isinstance(
            ctx.exclusion_reasons,
            dict,
        )
        or ctx.exclusion_reasons.get(
            "ai_assessment"
        ) != []
    ):

        deny("AI_ELIGIBILITY_UNCONFIRMED")


    if not policy.APPROVED_AI_VERSIONS:

        deny("MODEL_NOT_APPROVED")


    if (
        version is not None
        and version not in policy.APPROVED_AI_VERSIONS
    ):

        deny("MODEL_NOT_APPROVED")


def preflight_ai(
    db,
    observation_id,
):

    """Check new requests before loading model resources."""

    obs = db.scalar(

        select(ClinicalObservation)

        .where(
            ClinicalObservation.id
            == observation_id
        )

        .with_for_update()

    )

    if obs is None:

        raise HTTPException(
            status_code=404,
            detail="Observation not found",
        )


    prior = db.scalar(

        select(AIAssessment.id)

        .where(
            AIAssessment.observation_id
            == observation_id
        )

        .limit(1)

    )


    if prior is None:

        require_ai_context(
            db,
            obs,
        )


def assess_observation(db: Session, observation_id: UUID, bundle: dict,
                       reference: dict) -> AIAssessment | None:
    """Caller owns the transaction. Flush new observations before calling."""
    observation = db.scalar(
        select(ClinicalObservation)
        .where(ClinicalObservation.id == observation_id)
        .with_for_update()
    )
    if observation is None:
        return None

    existing = db.scalar(select(AIAssessment).where(
        AIAssessment.observation_id == observation_id,
        AIAssessment.model_version == bundle["version"],
    ))
    if existing is not None:
        return existing

    version = bundle.get("version")

    if (
        not isinstance(version, str)
        or not version.strip()
    ):

        raise HTTPException(
            status_code=409,
            detail="Missing AI model version",
        )

    require_ai_context(
        db,
        observation,
        version,
    )

    snapshot = {key: getattr(observation, key) for key in FEATURES}
    snapshot["temperature_c"] = float(snapshot["temperature_c"])
    result = explain(bundle, snapshot, reference)
    if result["version"] != version:

        raise HTTPException(
            status_code=409,
            detail="Inference model version changed",
        )

    record = AIAssessment(
        observation_id=observation_id,
        model_version=result["version"],
        algorithm="IsolationForest",
        anomaly_score=result["score"],
        threshold=result["threshold"],
        feature_effects=result["effects"],
        input_snapshot=snapshot,
        simulation_only=True,
    )
    db.add(record)
    db.flush()
    db.refresh(record)
    return record
