"""Restricted local simulation corrections and record-level correction history."""
import os
import secrets
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.delivery import BirthOutcome, DeliveryEpisode, NewbornLink
from app.models.pregnancy import PregnancyEpisode
from app.services.delivery_corrections import DeliveryCorrectionError, correct_delivery_records

router = APIRouter(prefix="/{delivery_id}/corrections", tags=["Simulation corrections"])
bearer = HTTPBearer(auto_error=False, scheme_name="SimulationReviewer")
DB = Annotated[Session, Depends(get_db)]
D, O, L, E = (m.__table__ for m in (DeliveryEpisode, BirthOutcome, NewbornLink, PregnancyEpisode))


def reviewer(response: Response, credentials: Annotated[
    HTTPAuthorizationCredentials | None, Depends(bearer)
]) -> str:
    """One local reviewer. Replace with application identity before multi-user use."""
    response.headers["Cache-Control"] = "no-store"
    actor = os.getenv("WARDLIGHT_SIM_REVIEWER", "").strip()
    key = os.getenv("WARDLIGHT_SIM_REVIEW_TOKEN", "")
    if not 1 <= len(actor) <= 120 or len(key.strip()) < 32:
        raise HTTPException(503, "Simulation reviewer disabled")
    if not credentials or not secrets.compare_digest(credentials.credentials.encode(), key.encode()):
        raise HTTPException(401, "Reviewer required", headers={"WWW-Authenticate": "Bearer"})
    return actor


Reviewer = Annotated[str, Depends(reviewer)]
Scope = Literal["delivery", "outcome", "link"]


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    scope: Scope
    reason: str = Field(min_length=1, max_length=4000)
    confirm_delivery_id: UUID
    outcome_id: UUID | None = None
    link_id: UUID | None = None

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value):
        if "\x00" in value:
            raise ValueError("Invalid reason")
        return value

    @model_validator(mode="after")
    def targets(self):
        if ((self.outcome_id is not None) != (self.scope != "delivery")
                or (self.link_id is not None) != (self.scope == "link")):
            raise ValueError("Target IDs must match correction scope")
        return self


class Receipt(BaseModel):
    simulation_only: Literal[True] = True
    scope: Scope
    delivery_id: UUID
    outcome_ids: tuple[UUID, ...]
    link_ids: tuple[UUID, ...]
    delivery_invalidated: bool
    corrected_at: datetime
    corrected_by: str
    reason: str


class Change(BaseModel):
    record_type: Scope
    record_id: UUID
    outcome_id: UUID | None
    fetus_id: UUID | None
    corrected_at: datetime
    corrected_by: str
    reason: str


    @field_validator("corrected_at")
    @classmethod
    def as_utc(cls, stamp):
        return stamp.astimezone(timezone.utc)


class History(BaseModel):
    delivery_id: UUID
    simulation_only: Literal[True] = True
    records: list[Change]


def _parent(patient, episode, identity):
    return sa.select(D.c.status).join(E, sa.and_(
        E.c.id == D.c.pregnancy_id, E.c.patient_id == D.c.patient_id
    )).where(D.c.id == identity, D.c.patient_id == patient, D.c.pregnancy_id == episode,
             D.c.simulation_only.is_(True), E.c.simulation_only.is_(True))


@router.post("")
def correct(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
            payload: Correction, actor: Reviewer, db: DB) -> Receipt:
    """Mark the target and its current dependent records as entered in error."""
    if payload.confirm_delivery_id != delivery_id:
        raise HTTPException(422, "Delivery confirmation mismatch")
    try:
        c = db.connection()
        status = c.scalar(_parent(patient_id, episode_id, delivery_id).with_for_update(of=D))
        if status is None:
            raise HTTPException(404, "Delivery unavailable")
        # Completed deliveries cannot accept a replacement outcome through Block 06.
        if status == "completed" and payload.scope == "outcome":
            raise HTTPException(409, "Completed delivery requires full delivery review")
        receipt = correct_delivery_records(
            c, patient_id=patient_id, pregnancy_id=episode_id, delivery_id=delivery_id,
            scope=payload.scope, reason=payload.reason, corrected_by=actor,
            outcome_id=payload.outcome_id, link_id=payload.link_id)
        result = Receipt.model_validate(receipt, from_attributes=True)
        db.commit()
        return result
    except DeliveryCorrectionError as exc:
        db.rollback()
        raise HTTPException(409, detail={"code": exc.code}) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Correction conflict") from exc
    except Exception:
        db.rollback()
        raise


@router.get("")
def history(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
            actor: Reviewer, db: DB) -> History:
    """One entry per invalidated row. No patient demographics or request keys."""
    if db.scalar(_parent(patient_id, episode_id, delivery_id)) is None:
        raise HTTPException(404, "Delivery unavailable")

    def selection(kind, table, outcome, fetus):
        return sa.select(sa.literal(kind).label("record_type"), table.c.id.label("record_id"),
                         outcome.label("outcome_id"), fetus.label("fetus_id"),
                         table.c.entered_in_error_at.label("corrected_at"),
                         table.c.entered_in_error_by.label("corrected_by"),
                         table.c.entered_in_error_reason.label("reason")).where(
                             table.c.simulation_only.is_(True))

    owned = sa.and_(O.c.delivery_id == delivery_id, O.c.patient_id == patient_id,
                    O.c.pregnancy_id == episode_id, O.c.simulation_only.is_(True))
    parent = selection("delivery", D, sa.null(), sa.null()).where(
        D.c.id == delivery_id, D.c.patient_id == patient_id,
        D.c.pregnancy_id == episode_id, D.c.status == "entered_in_error")
    outcomes = selection("outcome", O, O.c.id, O.c.fetus_id).where(
        owned, O.c.record_status == "entered_in_error")
    links = selection("link", L, O.c.id, O.c.fetus_id).select_from(
        L.join(O, O.c.id == L.c.birth_outcome_id)).where(
            owned, L.c.maternal_patient_id == patient_id, L.c.record_status == "entered_in_error")
    records = sa.union_all(parent, outcomes, links).subquery()
    rows = db.execute(sa.select(records).order_by(
        records.c.corrected_at.desc(), records.c.record_type, records.c.record_id)).mappings().all()
    return History(delivery_id=delivery_id, records=rows)
