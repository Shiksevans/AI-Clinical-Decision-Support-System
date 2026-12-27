from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.patient import (
    PatientCreate,
    PatientResponse,
)
from app.services.patient import create_patient


router = APIRouter(
    prefix="/patients",
    tags=["Patients"],
)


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
    """
    Register a synthetic patient and automatically
    generate a medical record number.
    """

    try:
        return create_patient(db, patient_data)

    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=409,
                detail="Medical record number conflict. Retry registration.",
            ) from error

        raise HTTPException(
            status_code=422,
            detail="Patient data violates a database constraint.",
        ) from error