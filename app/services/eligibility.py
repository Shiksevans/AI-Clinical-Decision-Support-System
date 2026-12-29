"""Population eligibility for WardLight synthetic assessments."""

from dataclasses import asdict, dataclass
from datetime import date, datetime


POLICY_VERSION = "simulation-1.0"

ADULT_DEMO_MINIMUM_AGE = 18


@dataclass(frozen=True, slots=True)
class AssessmentContext:

    date_of_birth: date | None

    observation_date: date

    eligible_adult_demo: bool = False

    pregnant: bool | None = None

    postpartum: bool | None = None

    simulation_only: bool = True

    patient_active: bool = True

    ai_model_population_confirmed: bool = False

    supported_setting: bool | None = None


@dataclass(frozen=True, slots=True)
class Decision:

    eligible: bool

    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EligibilityResult:

    policy_version: str

    simulation_only: bool

    age_years: int | None

    calendar_days: int | None

    population: str

    documentation: Decision

    adult_alerts: Decision

    news2: Decision

    ai_assessment: Decision

    def to_dict(self) -> dict:
        return asdict(self)


def _decision(reasons: list[str]) -> Decision:

    unique = tuple(dict.fromkeys(reasons))

    return Decision(
        eligible=not unique,
        reasons=unique,
    )


def _valid_date(value: object) -> bool:

    return (
        isinstance(value, date)
        and not isinstance(value, datetime)
    )


def calendar_age(
    birth: date,
    observed: date,
) -> int:

    if not _valid_date(birth):
        raise ValueError("Invalid birth date.")

    if not _valid_date(observed):
        raise ValueError("Invalid observation date.")

    if birth > observed:
        raise ValueError(
            "Observation predates birth."
        )

    return (
        observed.year
        - birth.year
        - (
            (observed.month, observed.day)
            < (birth.month, birth.day)
        )
    )


def population_label(
    years: int | None,
) -> str:

    if years is None:
        return "unknown"

    if years < 0:
        raise ValueError("Age cannot be negative.")

    if years == 0:
        return "under_one_year"

    if years < ADULT_DEMO_MINIMUM_AGE:
        return "paediatric"

    return "adult_demo_age"


def evaluate_eligibility(
    context: AssessmentContext,
) -> EligibilityResult:

    if not isinstance(context, AssessmentContext):
        raise TypeError(
            "AssessmentContext is required."
        )

    documentation_reasons: list[str] = []

    age_years = None
    calendar_days = None

    if context.simulation_only is not True:

        documentation_reasons.append(
            "SIMULATION_ONLY_REQUIRED"
        )

    if context.patient_active is not True:

        documentation_reasons.append(
            "PATIENT_INACTIVE"
        )

    if not _valid_date(context.observation_date):

        documentation_reasons.append(
            "INVALID_OBSERVATION_DATE"
        )

    if context.date_of_birth is None:

        documentation_reasons.append(
            "BIRTH_DATE_MISSING"
        )

    elif not _valid_date(context.date_of_birth):

        documentation_reasons.append(
            "INVALID_BIRTH_DATE"
        )

    elif _valid_date(context.observation_date):

        if context.date_of_birth > context.observation_date:

            documentation_reasons.append(
                "OBSERVATION_BEFORE_BIRTH"
            )

        else:

            age_years = calendar_age(
                context.date_of_birth,
                context.observation_date,
            )

            calendar_days = (
                context.observation_date
                - context.date_of_birth
            ).days

    population = population_label(age_years)

    shared = list(documentation_reasons)

    if age_years is None:

        shared.append(
            "AGE_UNAVAILABLE"
        )

    elif age_years < ADULT_DEMO_MINIMUM_AGE:

        shared.append(
            "OUTSIDE_ADULT_DEMO_AGE"
        )

    if context.eligible_adult_demo is not True:

        shared.append(
            "ADULT_DEMO_NOT_CONFIRMED"
        )

    if context.pregnant is True:

        shared.append(
            "PREGNANCY_CONTEXT_UNSUPPORTED"
        )

    elif context.pregnant is not False:

        shared.append(
            "PREGNANCY_CONTEXT_UNCONFIRMED"
        )

    if context.postpartum is True:

        shared.append(
            "POSTPARTUM_CONTEXT_UNSUPPORTED"
        )

    elif context.postpartum is not False:

        shared.append(
            "POSTPARTUM_CONTEXT_UNCONFIRMED"
        )

    if context.supported_setting is not True:

        shared.append(
            "SETTING_NOT_CONFIRMED"
        )

    alert_reasons = list(shared)

    news2_reasons = list(shared)

    ai_reasons = list(shared)

    if context.ai_model_population_confirmed is not True:

        ai_reasons.append(
            "AI_MODEL_POPULATION_UNCONFIRMED"
        )

    return EligibilityResult(

        policy_version=POLICY_VERSION,

        simulation_only=(
            context.simulation_only is True
        ),

        age_years=age_years,

        calendar_days=calendar_days,

        population=population,

        documentation=_decision(
            documentation_reasons
        ),

        adult_alerts=_decision(
            alert_reasons
        ),

        news2=_decision(
            news2_reasons
        ),

        ai_assessment=_decision(
            ai_reasons
        ),

    )
