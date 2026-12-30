"""Simulation-only postpartum recording and history routes."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Response,
)

from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.maternity_recording import (
    MaternityRecordingRequest,
    MaternityRecordingResponse,
)

from app.services.maternity_measurement_eligibility import (
    MaternityMeasurementError,
)

from app.services.maternity_observation import (
    MaternityObservationError,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingError,
)

from app.services.postpartum import (
    record_postpartum,
    postpartum_history,
)


router = APIRouter(tags=["Postpartum"])

DB = Annotated[Session, Depends(get_db)]

PATH = "/{episode_id}/deliveries/{delivery_id}/postpartum/observations"


@router.post(
    PATH,
    response_model=MaternityRecordingResponse,
    status_code=201,
    responses={
        200: {
            "model": MaternityRecordingResponse,
            "description": "Identical submission already recorded.",
        },
    },
    summary="Record a simulated postpartum observation",
)
def submit_postpartum_observation(
    patient_id: UUID,
    episode_id: UUID,
    delivery_id: UUID,
    payload: MaternityRecordingRequest,
    response: Response,
    db: DB,
    request_id: Annotated[
        UUID,
        Header(alias="Idempotency-Key"),
    ],
):

    try:

        result = record_postpartum(
            db,
            patient_id=patient_id,
            pregnancy_id=episode_id,
            delivery_id=delivery_id,
            request_id=request_id,
            panel=payload,
        )

    except MaternityMeasurementError as exc:

        raise HTTPException(
            status_code=422,
            detail=exc.detail(),
        ) from exc

    except (
        MaternityRecordingError,
        MaternityObservationError,
    ) as exc:

        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail(),
        ) from exc

    response.status_code = 201 if result.created else 200

    response.headers["Cache-Control"] = "no-store"
    response.headers["Idempotency-Key"] = str(result.panel_id)

    return MaternityRecordingResponse.model_validate(result)


@router.get(
    PATH,
    summary="Retrieve simulated postpartum observation history",
)
def get_postpartum_history(
    patient_id: UUID,
    episode_id: UUID,
    delivery_id: UUID,
    response: Response,
    db: DB,
    page: int = Query(default=1, ge=1, le=1000000),
    limit: int = Query(default=20, ge=1, le=100),
    start_at: AwareDatetime | None = None,
    end_at: AwareDatetime | None = None,
):

    response.headers["Cache-Control"] = "no-store"

    try:

        return postpartum_history(
            db,
            patient_id=patient_id,
            pregnancy_id=episode_id,
            delivery_id=delivery_id,
            page=page,
            limit=limit,
            start_at=start_at,
            end_at=end_at,
        )

    except MaternityRecordingError as exc:

        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail(),
        ) from exc
