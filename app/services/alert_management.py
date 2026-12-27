from datetime import datetime, timedelta, timezone
from math import ceil
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import (
    Patient,
    ClinicalAlert,
    ClinicalObservation,
)


class AlertNotFoundError(Exception):
    """Clinical alert does not exist."""


class AlertAlreadyAcknowledgedError(Exception):
    """Clinical alert has already been acknowledged."""


class AlertPatientNotFoundError(Exception):
    """Patient does not exist."""


def serialize_alert(
    alert: ClinicalAlert,
    patient_id: UUID,
) -> dict:
    """Prepare an alert response with patient identity."""

    return {
        "id": alert.id,
        "observation_id": alert.observation_id,
        "patient_id": patient_id,
        "rule_code": alert.rule_code,
        "rule_version": alert.rule_version,
        "category": alert.category,
        "severity": alert.severity,
        "title": alert.title,
        "measurement": alert.measurement,
        "measured_value": alert.measured_value,
        "unit": alert.unit,
        "trigger_condition": alert.trigger_condition,
        "explanation": alert.explanation,
        "reference_source": alert.reference_source,
        "status": alert.status,
        "created_at": alert.created_at,
        "acknowledged_at": alert.acknowledged_at,
        "acknowledged_by": alert.acknowledged_by,
        "is_acknowledged": alert.is_acknowledged,
    }


def get_alert_by_id(
    db: Session,
    alert_id: UUID,
) -> dict:
    """Retrieve an individual alert."""

    statement = (
        select(
            ClinicalAlert,
            ClinicalObservation.patient_id,
        )
        .join(
            ClinicalObservation,
            ClinicalAlert.observation_id
            == ClinicalObservation.id,
        )
        .where(
            ClinicalAlert.id == alert_id
        )
    )

    record = db.execute(statement).first()

    if record is None:
        raise AlertNotFoundError(
            "Clinical alert not found."
        )

    alert, patient_id = record

    return serialize_alert(alert, patient_id)


def get_alerts(
    db: Session,
    page: int = 1,
    limit: int = 10,
    severity: str | None = None,
    status: str | None = None,
    patient_id: UUID | None = None,
) -> dict:
    """Retrieve and filter clinical alerts."""

    conditions = []

    if severity is not None:

        conditions.append(
            ClinicalAlert.severity == severity
        )

    if status is not None:

        conditions.append(
            ClinicalAlert.status == status
        )

    if patient_id is not None:

        patient = db.get(Patient, patient_id)

        if patient is None:
            raise AlertPatientNotFoundError(
                "Patient not found."
            )

        conditions.append(
            ClinicalObservation.patient_id
            == patient_id
        )

    count_statement = (
        select(func.count())
        .select_from(ClinicalAlert)
        .join(
            ClinicalObservation,
            ClinicalAlert.observation_id
            == ClinicalObservation.id,
        )
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    total_pages = ceil(total / limit)

    offset = (page - 1) * limit

    # Open alerts appear first.
    status_priority = case(
        (ClinicalAlert.status == "OPEN", 1),
        else_=2,
    )

    # Higher display priority appears first.
    severity_priority = case(
        (ClinicalAlert.severity == "CRITICAL", 1),
        (ClinicalAlert.severity == "HIGH", 2),
        (ClinicalAlert.severity == "MODERATE", 3),
        (ClinicalAlert.severity == "LOW", 4),
        else_=5,
    )

    statement = (
        select(
            ClinicalAlert,
            ClinicalObservation.patient_id,
        )
        .join(
            ClinicalObservation,
            ClinicalAlert.observation_id
            == ClinicalObservation.id,
        )
        .where(*conditions)
        .order_by(
            status_priority.asc(),
            severity_priority.asc(),
            ClinicalAlert.created_at.desc(),
            ClinicalAlert.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    records = db.execute(statement).all()

    alerts = [
        serialize_alert(alert, record_patient_id)
        for alert, record_patient_id in records
    ]

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
        "alerts": alerts,
    }


def acknowledge_alert(
    db: Session,
    alert_id: UUID,
    acknowledged_by: str,
) -> dict:
    """Acknowledge a clinical alert."""

    try:

        statement = (
            select(ClinicalAlert)
            .where(
                ClinicalAlert.id == alert_id
            )
            .with_for_update()
            .execution_options(
                populate_existing=True
            )
        )

        alert = db.scalar(statement)

        if alert is None:
            raise AlertNotFoundError(
                "Clinical alert not found."
            )

        if alert.status == "ACKNOWLEDGED":
            raise AlertAlreadyAcknowledgedError(
                "This alert has already been acknowledged."
            )

        alert.status = "ACKNOWLEDGED"

        alert.acknowledged_at = func.clock_timestamp()

        alert.acknowledged_by = acknowledged_by

        db.flush()
        db.refresh(alert)

        result = get_alert_by_id(
            db=db,
            alert_id=alert_id,
        )

        db.commit()

        return result

    except Exception:

        db.rollback()
        raise


def get_alert_summary(db: Session) -> dict:
    """Calculate dashboard alert statistics."""

    last_24_hours = (
        datetime.now(timezone.utc)
        - timedelta(hours=24)
    )

    open_condition = (
        ClinicalAlert.status == "OPEN"
    )

    statement = (
        select(
            func.count(ClinicalAlert.id).label(
                "total_alerts"
            ),

            func.count(ClinicalAlert.id)
            .filter(open_condition)
            .label("open_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                ClinicalAlert.status == "ACKNOWLEDGED"
            )
            .label("acknowledged_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                open_condition,
                ClinicalAlert.severity == "CRITICAL",
            )
            .label("critical_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                open_condition,
                ClinicalAlert.severity == "HIGH",
            )
            .label("high_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                open_condition,
                ClinicalAlert.severity == "MODERATE",
            )
            .label("moderate_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                open_condition,
                ClinicalAlert.severity == "LOW",
            )
            .label("low_alerts"),

            func.count(
                func.distinct(
                    ClinicalObservation.patient_id
                )
            )
            .filter(open_condition)
            .label("patients_with_open_alerts"),

            func.count(ClinicalAlert.id)
            .filter(
                ClinicalAlert.created_at >= last_24_hours
            )
            .label("alerts_last_24_hours"),
        )
        .select_from(ClinicalAlert)
        .join(
            ClinicalObservation,
            ClinicalAlert.observation_id
            == ClinicalObservation.id,
        )
    )

    result = db.execute(statement).mappings().one()

    return dict(result)