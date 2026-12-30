"""Simulation-only delivery documentation, mounted on the maternity router."""
from typing import Annotated
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.delivery_corrections import router as correction_router, Reviewer, history
from app.routers.birth_outcomes import router as outcome_router
from app.models.delivery import DeliveryEpisode
from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.schemas.delivery import CompleteInput, DeliveryView, DraftInput, StartInput
from app.services.delivery_registration import (
    DeliveryRegistrationError, complete_delivery, register_delivery, start_delivery,
)

router = APIRouter(prefix="/{episode_id}/deliveries", tags=["Simulated deliveries"])
DB = Annotated[Session, Depends(get_db)]
delivery = DeliveryEpisode.__table__


def _write(db, operation):
    try:
        result = DeliveryView.model_validate(operation(db.connection()))
        db.commit()
        return result
    except DeliveryRegistrationError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, detail={"code": exc.code}) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, detail={"code": "delivery_constraint_conflict"}) from exc
    except Exception:
        db.rollback()
        raise


@router.post("", status_code=201, responses={200: {"model": DeliveryView}})
def register_simulated_delivery(
    patient_id: UUID, episode_id: UUID, payload: DraftInput, response: Response,
    db: DB, request_id: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> DeliveryView:
    """Create a draft. Retry the same payload with the same UUID for a replay."""
    def create(c):
        # Use the service's first lock before deciding whether this is a replay.
        c.scalar(sa.select(Patient.id).where(Patient.id == patient_id).with_for_update())
        prior = c.scalar(sa.select(delivery.c.id).where(
            delivery.c.patient_id == patient_id, delivery.c.idempotency_key == request_id))
        row = register_delivery(c, patient_id=patient_id, pregnancy_id=episode_id,
                                idempotency_key=request_id, **payload.model_dump())
        if prior == row["id"]:
            response.status_code = 200
        return row
    return _write(db, create)


@router.get("/current")
def get_current_delivery(patient_id: UUID, episode_id: UUID, db: DB) -> DeliveryView:
    """Return the non-invalidated delivery, including a completed delivery."""
    episode = PregnancyEpisode.__table__
    row = db.execute(sa.select(delivery).join(episode, sa.and_(
        delivery.c.patient_id == episode.c.patient_id,
        delivery.c.pregnancy_id == episode.c.id,
    )).where(
        delivery.c.patient_id == patient_id, delivery.c.pregnancy_id == episode_id,
        delivery.c.simulation_only.is_(True), episode.c.simulation_only.is_(True),
        delivery.c.status != "entered_in_error",
    )).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, detail={"code": "delivery_not_found"})
    return DeliveryView.model_validate(row)


@router.post("/{delivery_id}/start")
def start_simulated_delivery(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
                             payload: StartInput, db: DB) -> DeliveryView:
    return _write(db, lambda c: start_delivery(
        c, patient_id=patient_id, pregnancy_id=episode_id, delivery_id=delivery_id,
        started_at=payload.started_at))


@router.post("/{delivery_id}/complete")
def complete_simulated_delivery(patient_id: UUID, episode_id: UUID, delivery_id: UUID,
                                payload: CompleteInput, db: DB) -> DeliveryView:
    """Require complete outcomes. Pregnancy closure is a separate operation."""
    return _write(db, lambda c: complete_delivery(
        c, patient_id=patient_id, pregnancy_id=episode_id, delivery_id=delivery_id,
        completed_at=payload.completed_at))

router.include_router(outcome_router)
router.include_router(correction_router)


@router.get("/review")
def review_deliveries(patient_id: UUID, episode_id: UUID, actor: Reviewer, db: DB):
    """Reviewer-only history, including superseded deliveries in the same episode."""
    from app.models.delivery import BirthOutcome, NewbornLink

    d, e = delivery, PregnancyEpisode.__table__
    o, link = BirthOutcome.__table__, NewbornLink.__table__
    parents = db.execute(sa.select(d.c.id, d.c.status).join(e, sa.and_(
        e.c.id == d.c.pregnancy_id, e.c.patient_id == d.c.patient_id)).where(
        d.c.patient_id == patient_id, d.c.pregnancy_id == episode_id,
        d.c.simulation_only.is_(True), e.c.simulation_only.is_(True)
    ).order_by(d.c.created_at.desc(), d.c.id)).all()
    results = []
    for row in parents:
        targets = db.execute(sa.select(o.c.id, o.c.fetus_id, o.c.birth_order,
                                       link.c.id.label("link_id")).select_from(
            o.outerjoin(link, sa.and_(link.c.birth_outcome_id == o.c.id,
                                      link.c.maternal_patient_id == patient_id,
                                      link.c.simulation_only.is_(True),
                                      link.c.record_status == "current"))).where(
            o.c.delivery_id == row.id, o.c.patient_id == patient_id,
            o.c.pregnancy_id == episode_id, o.c.simulation_only.is_(True),
            o.c.record_status == "current").order_by(o.c.birth_order)).mappings().all()
        results.append(dict(id=row.id, status=row.status, targets=[dict(t) for t in targets],
                            records=history(patient_id, episode_id, row.id, actor, db).records))
    return dict(patient_id=patient_id, pregnancy_id=episode_id,
                simulation_only=True, deliveries=results)
