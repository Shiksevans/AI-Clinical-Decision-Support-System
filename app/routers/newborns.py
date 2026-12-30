"""Simulation-only newborn registration with explicit fetal identity confirmation."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.delivery import DeliveryInput
from app.services.delivery_registration import DeliveryRegistrationError
from app.services.newborns import register

router = APIRouter(tags=["Simulated newborns"])


class NewbornInput(DeliveryInput):
    fetus_id: UUID
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    sex: Literal["Male", "Female", "Unknown"]
    linked_by: str = Field(min_length=1, max_length=120)
    simulation_only: StrictBool

    @field_validator("simulation_only")
    @classmethod
    def simulation(cls, value):
        if not value:
            raise ValueError("Simulation only")
        return value

    @field_validator("first_name", "last_name", "linked_by")
    @classmethod
    def clean(cls, value):
        if any(ord(ch) < 32 for ch in value):
            raise ValueError("Invalid text")
        return value


class NewbornReceipt(BaseModel):
    id: UUID
    maternal_patient_id: UUID
    birth_outcome_id: UUID
    newborn_patient_id: UUID
    simulation_only: Literal[True]


@router.post("/{outcome_id}/newborn", status_code=201, responses={200: {"model": NewbornReceipt}})
def register_newborn(patient_id: UUID, episode_id: UUID, delivery_id: UUID, outcome_id: UUID,
                     payload: NewbornInput, response: Response, db: Annotated[Session, Depends(get_db)],
                     request_id: Annotated[UUID, Header(alias="Idempotency-Key")]) -> NewbornReceipt:
    try:
        row, created = register(db.connection(), patient_id, episode_id, delivery_id,
                                outcome_id, request_id, payload)
        receipt = NewbornReceipt.model_validate(row)
        db.commit()
        response.status_code = 201 if created else 200
        return receipt
    except DeliveryRegistrationError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, detail={"code": exc.code}) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, detail={"code": "newborn_constraint_conflict"}) from exc
    except Exception:
        db.rollback()
        raise


@router.get("/{outcome_id}/newborn")
def newborn_profile(patient_id: UUID, episode_id: UUID, delivery_id: UUID, outcome_id: UUID,
                    response: Response, db: Annotated[Session, Depends(get_db)]):
    """Show only the current newborn for this exact simulated outcome."""
    import sqlalchemy as sa
    from app.services.delivery_registration import E
    from app.services.newborns import B, D, F, L, O, P

    response.headers["Cache-Control"] = "no-store"
    tables = (E.join(D, D.c.pregnancy_id == E.c.id)
              .join(O, O.c.delivery_id == D.c.id)
              .join(F, F.c.id == O.c.fetus_id)
              .outerjoin(L, sa.and_(L.c.birth_outcome_id == O.c.id,
                                    L.c.maternal_patient_id == patient_id,
                                    L.c.record_status == "current", L.c.simulation_only.is_(True)))
              .outerjoin(P, P.c.id == L.c.newborn_patient_id)
              .outerjoin(B, B.c.patient_id == P.c.id))
    history = sa.exists(sa.select(1).select_from(L).where(
        L.c.birth_outcome_id == O.c.id).correlate(O))
    stmt = sa.select(O.c.fetus_id, history.label("history"), P.c.id, P.c.first_name,
                     P.c.last_name, P.c.medical_record_number, P.c.sex, P.c.date_of_birth,
                     P.c.is_active, B.c.local_birth_time, B.c.utc_offset_minutes).select_from(tables).where(
        E.c.patient_id == patient_id, E.c.id == episode_id, E.c.simulation_only.is_(True),
        D.c.patient_id == patient_id, D.c.id == delivery_id, D.c.status == "completed",
        D.c.simulation_only.is_(True), O.c.id == outcome_id, O.c.patient_id == patient_id,
        O.c.pregnancy_id == episode_id, O.c.simulation_only.is_(True), O.c.record_status == "current",
        O.c.outcome_code == "live_birth", F.c.pregnancy_id == episode_id, F.c.simulation_only.is_(True))
    row = db.execute(stmt).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, detail={"code": "live_birth_not_found"})
    profile = dict(row)
    fetus = profile.pop("fetus_id")
    previous = profile.pop("history")
    return dict(simulation_only=True, maternal_patient_id=patient_id, pregnancy_id=episode_id,
                delivery_id=delivery_id, birth_outcome_id=outcome_id, fetus_id=fetus,
                history=previous, profile=profile if profile["id"] else None)
