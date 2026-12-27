from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.patient import PatientResponse
from app.schemas.patient_update import PatientUpdate

from app.services.patient_management import (
    PatientNotFoundError,
    PatientStatusError,
    deactivate_patient,
    reactivate_patient,
    update_patient,
)


router = APIRouter(
    prefix="/patients",
    tags=["Patient Management"],
)


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="Update patient information",
)
def edit_patient(
    patient_id: UUID,
    patient_data: PatientUpdate,
    db: Session = Depends(get_db),
):
    """Update selected patient information."""

    try:
        return update_patient(
            db=db,
            patient_id=patient_id,
            patient_data=patient_data,
        )

    except PatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PatientStatusError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.patch(
    "/{patient_id}/deactivate",
    response_model=PatientResponse,
    summary="Deactivate a patient",
)
def deactivate_patient_record(
    patient_id: UUID,
    db: Session = Depends(get_db),
):
    """Deactivate a patient while preserving records."""

    try:
        return deactivate_patient(
            db=db,
            patient_id=patient_id,
        )

    except PatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PatientStatusError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.patch(
    "/{patient_id}/reactivate",
    response_model=PatientResponse,
    summary="Reactivate a patient",
)
def reactivate_patient_record(
    patient_id: UUID,
    db: Session = Depends(get_db),
):
    """Restore an inactive patient record."""

    try:
        return reactivate_patient(
            db=db,
            patient_id=patient_id,
        )

    except PatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except PatientStatusError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error