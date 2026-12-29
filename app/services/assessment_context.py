"""Create eligibility snapshots for synthetic observations."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssessmentContextRecord,
    ClinicalObservation,
    Patient,
)

from app.services.eligibility import (
    AssessmentContext,
    evaluate_eligibility,
)


class AssessmentContextError(ValueError):
    """Invalid assessment context."""


class DuplicateAssessmentContextError(
    AssessmentContextError
):
    """An eligibility snapshot already exists."""


def get_assessment_context(
    db: Session,
    observation_id,
) -> AssessmentContextRecord | None:

    return db.scalar(
        select(AssessmentContextRecord)
        .where(
            AssessmentContextRecord.observation_id
            == observation_id
        )
    )


def create_assessment_context(
    db: Session,
    *,
    observation: ClinicalObservation,
    patient: Patient,
    observation_date: date,
    eligible_adult_demo: bool = False,
    pregnant: bool | None = None,
    postpartum: bool | None = None,
    setting: str | None = None,
    supported_setting: bool | None = None,
    ai_model_population_confirmed: bool = False,
) -> AssessmentContextRecord:

    """Create a snapshot without committing the transaction."""

    if observation.id is None:

        raise AssessmentContextError(
            "Flush the observation before assessment."
        )

    if patient.id is None:

        raise AssessmentContextError(
            "Patient identity is required."
        )

    if observation.patient_id != patient.id:

        raise AssessmentContextError(
            "Observation and patient do not match."
        )

    if (
        observation.recorded_at is None
        or observation.recorded_at.utcoffset() is None
    ):

        raise AssessmentContextError(
            "A timezone-aware recording time is required."
        )

    if type(observation_date) is not date:

        raise AssessmentContextError(
            "A valid observation date is required."
        )

    if observation_date != observation.recorded_at.date():

        raise AssessmentContextError(
            "Observation date does not match recording time."
        )

    if setting is not None:

        if not isinstance(setting, str):

            raise AssessmentContextError(
                "Setting must be text."
            )

        setting = setting.strip()

        if not setting or len(setting) > 100:

            raise AssessmentContextError(
                "Setting must contain 1 to 100 characters."
            )

    if supported_setting is True and setting is None:

        raise AssessmentContextError(
            "A confirmed setting requires a setting name."
        )

    for name, value in {
        "eligible_adult_demo": eligible_adult_demo,
        "ai_model_population_confirmed":
            ai_model_population_confirmed,
    }.items():

        if type(value) is not bool:

            raise AssessmentContextError(
                f"{name} must be a boolean."
            )

    for name, value in {
        "pregnant": pregnant,
        "postpartum": postpartum,
        "supported_setting": supported_setting,
    }.items():

        if value is not None and type(value) is not bool:

            raise AssessmentContextError(
                f"{name} must be boolean or unknown."
            )

    existing = get_assessment_context(
        db,
        observation.id,
    )

    if existing is not None:

        raise DuplicateAssessmentContextError(
            "An assessment context already exists."
        )

    context = AssessmentContext(

        date_of_birth=patient.date_of_birth,

        observation_date=observation_date,

        eligible_adult_demo=eligible_adult_demo,

        pregnant=pregnant,

        postpartum=postpartum,

        simulation_only=True,

        patient_active=patient.is_active,

        ai_model_population_confirmed=(
            ai_model_population_confirmed
        ),

        supported_setting=supported_setting,

    )

    result = evaluate_eligibility(context)

    if not result.documentation.eligible:

        raise AssessmentContextError(
            "Documentation unavailable: "
            + ", ".join(
                result.documentation.reasons
            )
        )

    snapshot = AssessmentContextRecord(

        observation_id=observation.id,

        date_of_birth=patient.date_of_birth,

        observation_date=observation_date,

        age_years=result.age_years,

        calendar_days=result.calendar_days,

        population=result.population,

        setting=setting,

        supported_setting=supported_setting,

        eligible_adult_demo=eligible_adult_demo,

        pregnant=pregnant,

        postpartum=postpartum,

        patient_active=patient.is_active,

        ai_model_population_confirmed=(
            ai_model_population_confirmed
        ),

        documentation_eligible=(
            result.documentation.eligible
        ),

        adult_alerts_eligible=(
            result.adult_alerts.eligible
        ),

        news2_eligible=result.news2.eligible,

        ai_eligible=result.ai_assessment.eligible,

        exclusion_reasons={

            "documentation": list(
                result.documentation.reasons
            ),

            "adult_alerts": list(
                result.adult_alerts.reasons
            ),

            "news2": list(
                result.news2.reasons
            ),

            "ai_assessment": list(
                result.ai_assessment.reasons
            ),

        },

        policy_version=result.policy_version,

        simulation_only=True,

    )

    db.add(snapshot)
    db.flush()
    db.refresh(snapshot)

    return snapshot
