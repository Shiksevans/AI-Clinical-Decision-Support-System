from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.schemas.patient_update import PatientUpdate


class PatientNotFoundError(Exception):
    """Raised when a patient does not exist."""


class PatientStatusError(Exception):
    """Raised when a status change is invalid."""


def get_patient_for_update(
    db: Session,
    patient_id: UUID,
) -> Patient:
    """Retrieve and lock a patient during modification."""

    statement = (
        select(Patient)
        .where(Patient.id == patient_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    patient = db.scalar(statement)

    if patient is None:
        raise PatientNotFoundError(
            "Patient not found."
        )

    return patient


def update_patient(
    db: Session,
    patient_id: UUID,
    patient_data: PatientUpdate,
) -> Patient:
    """Update only the supplied patient fields."""

    try:
        patient = get_patient_for_update(
            db,
            patient_id,
        )

        if not patient.is_active:
            raise PatientStatusError(
                "Reactivate the patient before editing."
            )

        update_data = patient_data.model_dump(
            exclude_unset=True
        )

        for field, value in update_data.items():
            setattr(patient, field, value)

        db.commit()
        db.refresh(patient)

        return patient

    except Exception:
        db.rollback()
        raise


def deactivate_patient(
    db: Session,
    patient_id: UUID,
) -> Patient:
    """Deactivate a patient without deleting records."""

    try:
        patient = get_patient_for_update(
            db,
            patient_id,
        )

        if not patient.is_active:
            raise PatientStatusError(
                "Patient is already inactive."
            )

        patient.is_active = False

        db.commit()
        db.refresh(patient)

        return patient

    except Exception:
        db.rollback()
        raise


def reactivate_patient(
    db: Session,
    patient_id: UUID,
) -> Patient:
    """Restore an inactive patient record."""

    try:
        patient = get_patient_for_update(
            db,
            patient_id,
        )

        if patient.is_active:
            raise PatientStatusError(
                "Patient is already active."
            )

        patient.is_active = True

        db.commit()
        db.refresh(patient)

        return patient

    except Exception:
        db.rollback()
        raise