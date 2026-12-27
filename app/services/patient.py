from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.schemas.patient import PatientCreate


def generate_medical_record_number() -> str:
    """Generate a random medical record number."""

    return f"MRN-{uuid4().hex[:16].upper()}"


def create_patient(
    db: Session,
    patient_data: PatientCreate,
) -> Patient:
    """Register a patient in PostgreSQL."""

    patient = Patient(
        medical_record_number=(
            generate_medical_record_number()
        ),
        **patient_data.model_dump(),
    )

    try:
        db.add(patient)
        db.commit()
        db.refresh(patient)

        return patient

    except IntegrityError:
        db.rollback()
        raise