from math import ceil
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.schemas.patient import PatientCreate


from datetime import datetime
from app.models.birth import BirthDetails
from app.services.prematurity import perinatal_age


BIRTH = {
    "local_birth_time",
    "utc_offset_minutes",
    "gestational_age_days",
}


def with_age(patient, birth):

    if patient is None:
        return None

    values = {
        key: getattr(birth, key, None)
        for key in BIRTH
    }

    now = datetime.now().astimezone()

    try:
        info = perinatal_age(
            patient.date_of_birth,
            as_of=now,
            **values,
        )

    except ValueError:
        info = {
            "status": "check_birth_details"
        }

    patient.age_details = dict(
        info,
        **values,
        as_of=now,
    )

    return patient


def generate_medical_record_number() -> str:
    """Generate a unique medical record number."""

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
        **patient_data.model_dump(exclude=BIRTH),
    )

    try:
        db.add(patient)
        db.flush()

        values = patient_data.model_dump(
            include=BIRTH,
            exclude_none=True,
        )

        birth = None

        if values:
            birth = BirthDetails(
                patient_id=patient.id,
                **values,
            )

            db.add(birth)
            db.flush()

        with_age(patient, birth)

        db.commit()
        db.refresh(patient)

        return patient

    except IntegrityError:
        db.rollback()
        raise


def get_patient_by_id(
    db: Session,
    patient_id: UUID,
) -> Patient | None:
    """Retrieve an individual patient by UUID."""

    patient = db.get(Patient, patient_id)

    return with_age(
        patient,
        db.get(BirthDetails, patient_id)
        if patient else None,
    )


def get_patients(
    db: Session,
    page: int = 1,
    limit: int = 10,
    search: str | None = None,
    is_active: bool | None = None,
    sort_by: str = "created_at",
    order: str = "desc",
) -> dict:
    """Retrieve, search, filter and paginate patients."""

    conditions = []

    # Search patient records
    if search:
        term = search.strip()

        full_name = (
            Patient.first_name
            + " "
            + Patient.last_name
        )

        conditions.append(
            or_(
                Patient.first_name.icontains(
                    term, autoescape=True
                ),
                Patient.last_name.icontains(
                    term, autoescape=True
                ),
                full_name.icontains(
                    term, autoescape=True
                ),
                Patient.medical_record_number.icontains(
                    term, autoescape=True
                ),
            )
        )

    # Filter by active status
    if is_active is not None:
        conditions.append(
            Patient.is_active.is_(is_active)
        )

    # Count matching patients
    count_statement = (
        select(func.count())
        .select_from(Patient)
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    # Define allowed sorting columns
    sorting_columns = {
        "created_at": Patient.created_at,
        "first_name": Patient.first_name,
        "last_name": Patient.last_name,
        "medical_record_number": (
            Patient.medical_record_number
        ),
    }

    sort_column = sorting_columns[sort_by]

    if order == "asc":
        sorting = sort_column.asc()
    else:
        sorting = sort_column.desc()

    # Calculate pagination
    offset = (page - 1) * limit
    total_pages = ceil(total / limit)

    # Retrieve patient records
    statement = (
        select(Patient)
        .where(*conditions)
        .order_by(sorting, Patient.id.asc())
        .offset(offset)
        .limit(limit)
    )

    patients = db.scalars(statement).all()

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
        "patients": patients,
    }
