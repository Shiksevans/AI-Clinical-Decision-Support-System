"""One current synthetic birth outcome per fetus. Caller owns the transaction."""
from datetime import datetime, timezone

import sqlalchemy as sa

from app.schemas.birth_outcomes import OutcomeInput
from app.services.delivery_registration import (
    D, E, EAT, F, O, _lock, _parents, _require,
)


def current_outcomes(c, patient_id, pregnancy_id, delivery_id):
    # One statement keeps the parent and its current outcomes on the same snapshot.
    scope = sa.and_(D.c.id == delivery_id, D.c.patient_id == patient_id,
                    D.c.pregnancy_id == pregnancy_id, D.c.simulation_only.is_(True),
                    D.c.status != "entered_in_error", E.c.simulation_only.is_(True))
    joined = D.join(E, sa.and_(D.c.pregnancy_id == E.c.id, D.c.patient_id == E.c.patient_id))
    joined = joined.outerjoin(O, sa.and_(
        O.c.delivery_id == D.c.id, O.c.patient_id == D.c.patient_id,
        O.c.pregnancy_id == D.c.pregnancy_id, O.c.simulation_only.is_(True),
        O.c.record_status == "current"))
    rows = c.execute(sa.select(O).select_from(joined).where(scope)
                     .order_by(O.c.birth_order)).mappings().all()
    _require(rows, "delivery_not_found", 404)
    return [dict(row) for row in rows if row.id is not None]


def record_outcome(c, patient_id, pregnancy_id, delivery_id, request_id, payload: OutcomeInput):
    _, episode = _parents(c, patient_id, pregnancy_id, request_id)
    delivery = _lock(c, D, D.c.id == delivery_id, D.c.patient_id == patient_id,
                     D.c.pregnancy_id == pregnancy_id, D.c.simulation_only.is_(True))
    _require(delivery is not None, "delivery_not_found", 404)
    _require(delivery.status != "entered_in_error", "invalid_delivery")
    data = payload.model_dump()
    at = data["birth_at"] = payload.birth_at.astimezone(timezone.utc)
    previous = _lock(c, O, O.c.delivery_id == delivery_id, O.c.idempotency_key == request_id)
    if previous is not None:
        _require(previous.record_status == "current", "invalidated_request")
        _require(all(previous[k] == v for k, v in data.items()), "request_conflict")
        return dict(previous), False
    _require(delivery.status == "in_progress", "delivery_not_in_progress")
    _require(delivery.started_at <= at <= datetime.now(timezone.utc), "invalid_birth_time", 422)
    fetus = _lock(c, F, F.c.id == payload.fetus_id, F.c.pregnancy_id == pregnancy_id)
    _require(fetus is not None, "fetus_not_found", 404)
    _require(fetus.simulation_only and fetus.status == "active", "inactive_fetus")
    if fetus.identified_on is not None:
        _require(at.astimezone(EAT).date() >= fetus.identified_on, "before_identification", 422)
    else:
        _require(at >= fetus.created_at, "unconfirmed_fetal_history", 409)
    count = episode.fetal_count
    _require(count is not None, "unknown_fetal_count")
    _require(payload.birth_order <= count, "order_exceeds_count", 422)
    for other in current_outcomes(c, patient_id, pregnancy_id, delivery_id):
        _require(other["fetus_id"] != payload.fetus_id, "fetus_already_recorded")
        _require(other["birth_order"] != payload.birth_order, "order_already_recorded")
        other_at = other["birth_at"]
        _require(other_at is not None, "missing_existing_birth_time")
        consistent = at <= other_at if payload.birth_order < other["birth_order"] else at >= other_at
        _require(consistent, "birth_order_time_conflict", 422)
    with c.begin_nested():
        stmt = O.insert().values(**data, patient_id=patient_id, pregnancy_id=pregnancy_id,
                                 delivery_id=delivery_id, idempotency_key=request_id,
                                 simulation_only=True, record_status="current")
        return dict(c.execute(stmt.returning(O)).mappings().one()), True
