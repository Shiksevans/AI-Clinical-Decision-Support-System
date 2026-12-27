from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ClinicalAlert,
    ClinicalObservation,
    Patient,
)

from app.services.alert_rules import (
    DemoPolicy,
    evaluate_demo,
)


class AlertEligibilityError(Exception):
    """Observation is outside the demo rule scope."""


def calculate_age_on_date(
    birth_date: date,
    observation_date: date,
) -> int:
    """Calculate patient age when observed."""

    return (
        observation_date.year
        - birth_date.year
        - (
            (
                observation_date.month,
                observation_date.day,
            )
            < (
                birth_date.month,
                birth_date.day,
            )
        )
    )


def generate_observation_alerts(
    db: Session,
    observation: ClinicalObservation,
    patient: Patient,
    *,
    eligible_adult: bool,
    policy: DemoPolicy = DemoPolicy(),
) -> list[ClinicalAlert]:
    """
    Generate and stage alerts for a synthetic observation.

    The calling service controls the database transaction.
    """

    if observation.patient_id != patient.id:
        raise ValueError(
            "Observation does not belong to this patient."
        )

    if observation.id is None:
        raise ValueError(
            "Observation must be flushed before evaluation."
        )

    age = calculate_age_on_date(
        patient.date_of_birth,
        observation.recorded_at.date(),
    )

    if eligible_adult is not True or age < 18:
        raise AlertEligibilityError(
            "Only explicitly eligible synthetic adult "
            "scenarios can be evaluated."
        )

    readings = {
        "heart_rate": observation.heart_rate,
        "respiratory_rate": observation.respiratory_rate,
        "systolic_bp": observation.systolic_bp,
        "temperature_c": observation.temperature_c,
    }

    generated_flags = evaluate_demo(
        readings,
        eligible_adult=True,
        policy=policy,
    )

    alerts = []

    for flag in generated_flags:

        existing_alert = db.scalar(
            select(ClinicalAlert).where(
                ClinicalAlert.observation_id
                == observation.id,

                ClinicalAlert.rule_code
                == flag["rule_code"],

                ClinicalAlert.rule_version
                == flag["rule_version"],
            )
        )

        if existing_alert is not None:
            continue

        alert = ClinicalAlert(
            observation_id=observation.id,
            **flag,
        )

        db.add(alert)
        alerts.append(alert)

    db.flush()

    return alerts


def get_observation_alerts(
    db: Session,
    observation_id: UUID,
) -> list[ClinicalAlert]:
    """Retrieve alerts linked to an observation."""

    statement = (
        select(ClinicalAlert)
        .where(
            ClinicalAlert.observation_id
            == observation_id
        )
        .order_by(
            ClinicalAlert.created_at.desc(),
            ClinicalAlert.id.desc(),
        )
    )

    return list(db.scalars(statement).all())