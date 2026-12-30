"""Synthetic pregnancy and fetal identity endpoints."""

from uuid import UUID
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.delivery import router as delivery_router

from fastapi import Header, HTTPException, Response

from app.schemas.maternity_recording import (
    MaternityRecordingRequest,
    MaternityRecordingResponse,
)

from app.services.maternity_observation import (
    MaternityObservationError,
    record_maternity_observation,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingError,
)

from app.services.maternity_measurement_eligibility import (
    MaternityMeasurementError,
)


from app.schemas.maternity import (
    PregnancyCreate,
    PregnancyResponse,
    PregnancyHistory,
    FetusRegistration,
    FetusResponse,
)

from app.services import maternity

from datetime import date
from typing import Literal

from app.services import maternity_history
from app.schemas.maternity_history import (
    MaternityHistoricalPanel,
    MaternityHistoryPage,
    MaternityTrendResponse,
)


router = APIRouter(
    prefix="/patients/{patient_id}/pregnancies",
    tags=["Maternity and obstetric history"],
)

DB = Annotated[Session, Depends(get_db)]


@router.post(
    "",
    response_model=PregnancyResponse,
    status_code=201,
)
def register_pregnancy(
    patient_id: UUID,
    payload: PregnancyCreate,
    db: DB,
):

    return maternity.create_pregnancy(
        db,
        patient_id,
        payload,
    )


@router.get(
    "",
    response_model=PregnancyHistory,
)
def list_pregnancies(
    patient_id: UUID,
    db: DB,
    page: int = Query(default=1, ge=1, le=1000000),
    limit: int = Query(default=10, ge=1, le=100),
):

    return maternity.pregnancy_history(
        db,
        patient_id,
        page,
        limit,
    )


@router.get(
    "/active",
    response_model=PregnancyResponse,
)
def get_active_pregnancy(
    patient_id: UUID,
    db: DB,
):

    return maternity.active_pregnancy(
        db,
        patient_id,
    )


@router.get(
    "/{episode_id}",
    response_model=PregnancyResponse,
)
def get_pregnancy(
    patient_id: UUID,
    episode_id: UUID,
    db: DB,
):

    return maternity.pregnancy_detail(
        db,
        patient_id,
        episode_id,
    )


@router.post(
    "/{episode_id}/fetuses",
    response_model=PregnancyResponse,
    status_code=201,
)
def register_fetal_identities(
    patient_id: UUID,
    episode_id: UUID,
    payload: FetusRegistration,
    db: DB,
):

    return maternity.register_fetuses(
        db,
        patient_id,
        episode_id,
        payload,
    )


@router.get(
    "/{episode_id}/fetuses",
    response_model=list[FetusResponse],
)
def list_fetal_identities(
    patient_id: UUID,
    episode_id: UUID,
    db: DB,
):

    maternity.require_patient(
        db,
        patient_id,
    )

    episode = maternity.require_episode(
        db,
        patient_id,
        episode_id,
    )

    return maternity.episode_fetuses(
        db,
        episode.id,
    )



@router.post(
    "/{episode_id}/observations",
    response_model=MaternityRecordingResponse,
    status_code=201,
    summary="Record maternal or individual fetal observations",
    responses={
        200: {
            "model": MaternityRecordingResponse,
            "description": "Identical submission already recorded.",
        },
        404: {
            "description": "Patient, pregnancy or fetus unavailable.",
        },
        409: {
            "description": "Recording or request identity conflict.",
        },
        422: {
            "description": "Invalid observation submission.",
        },
    },
)
def submit_maternity_observation(
    patient_id: UUID,
    episode_id: UUID,
    payload: MaternityRecordingRequest,
    response: Response,
    db: DB,
    request_id: Annotated[
        UUID,
        Header(
            alias="Idempotency-Key",
            description=(
                "Unique request UUID. Reuse only when retrying "
                "the identical observation submission."
            ),
        ),
    ],
):
    """Save a simulation-only maternity observation atomically.

    The patient and pregnancy identities come from the URL.
    Individual fetal recording requires a registered fetal UUID.
    No adult scoring, automatic alerts or AI inference are performed.
    """

    try:

        result = record_maternity_observation(
            db,
            patient_id=patient_id,
            pregnancy_id=episode_id,
            request_id=request_id,
            panel=payload,
        )

    except MaternityMeasurementError as error:

        raise HTTPException(
            status_code=422,
            detail=error.detail(),
        ) from error

    except (
        MaternityRecordingError,
        MaternityObservationError,
    ) as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=error.detail(),
        ) from error

    response.status_code = (
        201 if result.created else 200
    )

    response.headers["Cache-Control"] = "no-store"

    response.headers["Idempotency-Key"] = str(
        result.panel_id
    )

    return MaternityRecordingResponse.model_validate(
        result
    )


@router.get(
    "/{episode_id}/observations",
    response_model=MaternityHistoryPage,
    summary="Retrieve maternal or individual fetal observation history",
)
def maternity_observation_history(
    patient_id: UUID,
    episode_id: UUID,
    response: Response,
    db: DB,
    subject_type: Literal["maternal", "fetal"],
    fetus_id: UUID | None = None,
    page: int = Query(default=1, ge=1, le=1000000),
    limit: int = Query(default=20, ge=1, le=100),
    start_date: date | None = None,
    end_date: date | None = None,
):
    response.headers["Cache-Control"] = "no-store"

    return maternity_history.history(
        db,
        patient_id,
        episode_id,
        subject_type,
        fetus_id,
        page,
        limit,
        start_date,
        end_date,
    )


@router.get(
    "/{episode_id}/observations/trends/{code}",
    response_model=MaternityTrendResponse,
    summary="Retrieve chronological maternity measurement trends",
)
def maternity_observation_trends(
    patient_id: UUID,
    episode_id: UUID,
    code: str,
    response: Response,
    db: DB,
    subject_type: Literal["maternal", "fetal"],
    fetus_id: UUID | None = None,
    revision: int = Query(default=1, ge=1, le=2147483647),
    limit: int = Query(default=100, ge=1, le=500),
    start_date: date | None = None,
    end_date: date | None = None,
):
    response.headers["Cache-Control"] = "no-store"

    return maternity_history.trends(
        db,
        patient_id,
        episode_id,
        subject_type,
        fetus_id,
        code,
        revision,
        limit,
        start_date,
        end_date,
    )


@router.get(
    "/{episode_id}/observations/{panel_id}",
    response_model=MaternityHistoricalPanel,
    summary="Retrieve one maternity observation and its readings",
)
def maternity_observation_detail(
    patient_id: UUID,
    episode_id: UUID,
    panel_id: UUID,
    response: Response,
    db: DB,
    subject_type: Literal["maternal", "fetal"],
    fetus_id: UUID | None = None,
):
    response.headers["Cache-Control"] = "no-store"

    return maternity_history.observation(
        db,
        patient_id,
        episode_id,
        panel_id,
        subject_type,
        fetus_id,
    )

router.include_router(delivery_router)

# Simulation-only postpartum observations.
from app.routers.postpartum import router as postpartum_router
router.include_router(postpartum_router)

from app.routers.neonatal import router as neonatal_router
router.include_router(neonatal_router)
