
"""Synthetic pregnancy and fetal identity endpoints."""

from uuid import UUID
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.maternity import (
    PregnancyCreate,
    PregnancyResponse,
    PregnancyHistory,
    FetusRegistration,
    FetusResponse,
)

from app.services import maternity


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
