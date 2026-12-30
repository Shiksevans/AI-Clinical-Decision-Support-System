"""Simulation birth outcomes under a specific delivery."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.newborns import router as newborn_router
from app.schemas.birth_outcomes import OutcomeInput, OutcomeList, OutcomeView
from app.services.birth_outcomes import current_outcomes, record_outcome
from app.services.delivery_registration import DeliveryRegistrationError

router = APIRouter(prefix="/{delivery_id}/outcomes", tags=["Simulated birth outcomes"])
DB = Annotated[Session, Depends(get_db)]


@router.post("", status_code=201, responses={200: {"model": OutcomeView}})
def register_birth_outcome(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
                           payload: OutcomeInput, response: Response, db: DB,
                           request_id: Annotated[UUID, Header(alias="Idempotency-Key")]) -> OutcomeView:
    try:
        row, created = record_outcome(db.connection(), patient_id, episode_id,
                                      delivery_id, request_id, payload)
        result = OutcomeView.model_validate(row)
        db.commit()
        response.status_code = 201 if created else 200
        return result
    except DeliveryRegistrationError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, detail={"code": exc.code}) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, detail={"code": "outcome_constraint_conflict"}) from exc
    except Exception:
        db.rollback()
        raise


@router.get("")
def list_birth_outcomes(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
                        db: DB) -> OutcomeList:
    try:
        rows = current_outcomes(db.connection(), patient_id, episode_id, delivery_id)
        return OutcomeList(delivery_id=delivery_id, outcomes=rows)
    except DeliveryRegistrationError as exc:
        raise HTTPException(exc.status_code, detail={"code": exc.code}) from exc

router.include_router(newborn_router)
