from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.observation import (
    ObservationCreate,
    ObservationResponse,
    ObservationListResponse,
    ObservationTrendResponse,
)

from app.services.observation import (
    InactivePatientError,
    ObservationNotFoundError,
    ObservationPatientNotFoundError,
    create_observation,
    get_latest_observation,
    get_observation_by_id,
    get_observation_trends,
    get_patient_observations,
)


router = APIRouter(
    tags=["Clinical Observations"],
)


@router.post(
    "/patients/{patient_id}/observations",
    response_model=ObservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record patient vital signs",
)
def record_observation(
    patient_id: UUID,
    observation_data: ObservationCreate,
    db: Session = Depends(get_db),
):
    """Record a new set of clinical measurements."""

    try:
        return create_observation(
            db=db,
            patient_id=patient_id,
            observation_data=observation_data,
        )

    except ObservationPatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except InactivePatientError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get(
    "/patients/{patient_id}/observations",
    response_model=ObservationListResponse,
    summary="Retrieve observation history",
)
def observation_history(
    patient_id: UUID,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Retrieve paginated patient measurements."""

    try:
        return get_patient_observations(
            db=db,
            patient_id=patient_id,
            page=page,
            limit=limit,
        )

    except ObservationPatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.get(
    "/patients/{patient_id}/observations/latest",
    response_model=ObservationResponse,
    summary="Retrieve latest vital signs",
)
def latest_observation(
    patient_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve the latest recorded measurements."""

    try:
        return get_latest_observation(
            db=db,
            patient_id=patient_id,
        )

    except (
        ObservationPatientNotFoundError,
        ObservationNotFoundError,
    ) as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.get(
    "/patients/{patient_id}/observations/trends",
    response_model=ObservationTrendResponse,
    summary="Retrieve vital sign trends",
)
def observation_trends(
    patient_id: UUID,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Return chronological data for monitoring charts."""

    try:
        return get_observation_trends(
            db=db,
            patient_id=patient_id,
            limit=limit,
        )

    except ObservationPatientNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.get(
    "/observations/{observation_id}",
    response_model=ObservationResponse,
    summary="Retrieve an individual observation",
)
def retrieve_observation(
    observation_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve a specific observation using its UUID."""

    try:
        return get_observation_by_id(
            db=db,
            observation_id=observation_id,
        )

    except ObservationNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error