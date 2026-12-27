from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.patient import (
    PatientCreate,
    PatientResponse,
    PatientListResponse,
)
from app.services.patient import (
    create_patient,
    get_patient_by_id,
    get_patients,
)


router = APIRouter(
    prefix="/patients",
    tags=["Patients"],
)


# -----------------------------------------
# REGISTER PATIENT
# -----------------------------------------

@router.post(
    "/",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient",
)
def register_patient(
    patient_data: PatientCreate,
    db: Session = Depends(get_db),
):
    """Register a synthetic patient."""

    try:
        return create_patient(db, patient_data)

    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=409,
                detail="Medical record number conflict. "
                       "Retry registration.",
            ) from error

        raise HTTPException(
            status_code=422,
            detail="Patient data violates a database constraint.",
        ) from error


# -----------------------------------------
# LIST PATIENTS
# -----------------------------------------

@router.get(
    "/",
    response_model=PatientListResponse,
    summary="Retrieve registered patients",
)
def list_patients(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    is_active: bool | None = Query(default=None),
    sort_by: Literal[
        "created_at",
        "first_name",
        "last_name",
        "medical_record_number",
    ] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
):
    """Retrieve patients with filtering and pagination."""

    return get_patients(
        db=db,
        page=page,
        limit=limit,
        is_active=is_active,
        sort_by=sort_by,
        order=order,
    )


# -----------------------------------------
# SEARCH PATIENTS
# -----------------------------------------

@router.get(
    "/search",
    response_model=PatientListResponse,
    summary="Search patient records",
)
def search_patients(
    q: str = Query(
        ...,
        min_length=1,
        max_length=100,
        description="Patient name or medical record number",
    ),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Search patients using names or record numbers."""

    if not q.strip():
        raise HTTPException(
            status_code=422,
            detail="Search term cannot be empty.",
        )

    return get_patients(
        db=db,
        page=page,
        limit=limit,
        search=q,
        is_active=is_active,
    )


# -----------------------------------------
# RETRIEVE INDIVIDUAL PATIENT
# -----------------------------------------

@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="Retrieve individual patient",
)
def retrieve_patient(
    patient_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve a patient's complete record."""

    patient = get_patient_by_id(
        db=db,
        patient_id=patient_id,
    )

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found.",
        )

    return patient