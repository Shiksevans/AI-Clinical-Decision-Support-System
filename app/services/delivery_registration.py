"""Simulation delivery lifecycle. Caller owns the PostgreSQL transaction."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

import sqlalchemy as sa

from app.models.delivery import BirthOutcome, DeliveryEpisode
from app.models.fetus import PregnancyFetus
from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode

P = Patient.__table__
E = PregnancyEpisode.__table__
D = DeliveryEpisode.__table__
F = PregnancyFetus.__table__
O = BirthOutcome.__table__
EAT = timezone(timedelta(hours=3))


class DeliveryRegistrationError(ValueError):
    def __init__(self, code, status_code=409):
        self.code = code
        self.status_code = status_code
        super().__init__(code)


def _require(ok, code, status=409):
    if not ok:
        raise DeliveryRegistrationError(code, status)


def _text(value, limit=None):
    _require(isinstance(value, str) and value.strip() and "\x00" not in value,
             "invalid_text", 422)
    value = value.strip()
    _require(limit is None or len(value) <= limit, "text_too_long", 422)
    return value


def _lock(c, table, *conditions):
    return c.execute(sa.select(table).where(*conditions).with_for_update()).mappings().one_or_none()


def _parents(c, patient_id, pregnancy_id, key):
    _require(c.dialect.name == "postgresql" and c.in_transaction(),
             "postgresql_transaction_required")
    _require(all(isinstance(x, UUID) and x.int for x in (patient_id, pregnancy_id, key)),
             "invalid_identity", 422)
    patient = _lock(c, P, P.c.id == patient_id)
    _require(patient is not None, "patient_not_found", 404)
    episode = _lock(c, E, E.c.id == pregnancy_id, E.c.patient_id == patient_id)
    _require(episode is not None, "pregnancy_not_found", 404)
    _require(patient.is_active, "inactive_patient")
    _require(episode.simulation_only is True, "simulation_required")
    _require(episode.status == "active" and episode.pregnancy_end_date is None,
             "inactive_pregnancy")
    return patient, episode


def register_delivery(c, *, patient_id, pregnancy_id, idempotency_key,
                      recorded_by, facility=None, notes=None):
    """Exact retries return the same delivery in its current state."""
    values = dict(pregnancy_id=pregnancy_id, recorded_by=_text(recorded_by, 120),
                  facility=None if facility is None else _text(facility, 160),
                  notes=None if notes is None else _text(notes))
    _parents(c, patient_id, pregnancy_id, idempotency_key)
    prior = _lock(c, D, D.c.patient_id == patient_id,
                  D.c.idempotency_key == idempotency_key)
    if prior is not None:
        _require(prior.status != "entered_in_error", "invalidated_request")
        _require(all(prior[k] == v for k, v in values.items()), "request_conflict")
        return dict(prior)
    existing = _lock(c, D, D.c.pregnancy_id == pregnancy_id,
                     D.c.status != "entered_in_error")
    _require(existing is None, "delivery_exists")
    insert = D.insert().values(**values, patient_id=patient_id, simulation_only=True,
                               status="draft", idempotency_key=idempotency_key)
    with c.begin_nested():
        return dict(c.execute(insert.returning(D)).mappings().one())


def _fetal_ids(c, episode):
    fetuses = c.execute(sa.select(F).where(
        F.c.pregnancy_id == episode.id, F.c.status != "entered_in_error"
    ).order_by(F.c.id).with_for_update()).mappings().all()
    _require(episode.fetal_count and len(fetuses) == episode.fetal_count
             and all(f.simulation_only for f in fetuses), "identity_count_mismatch")
    return {f.id for f in fetuses}


def _transition(c, patient_id, pregnancy_id, delivery_id, at, completing):
    patient, episode = _parents(c, patient_id, pregnancy_id, delivery_id)
    row = _lock(c, D, D.c.id == delivery_id, D.c.patient_id == patient_id,
                D.c.pregnancy_id == pregnancy_id)
    _require(row is not None, "delivery_not_found", 404)
    _require(row.simulation_only and row.status != "entered_in_error", "invalid_delivery")
    _require(isinstance(at, datetime) and at.utcoffset() is not None, "timezone_required", 422)
    at = at.astimezone(timezone.utc)
    _require(at <= datetime.now(timezone.utc), "future_time", 422)
    day = at.astimezone(EAT).date()
    _require(day >= patient.date_of_birth, "before_patient_birth", 422)
    lmp = episode.last_menstrual_period
    _require(day >= lmp if lmp else at >= episode.created_at, "before_pregnancy", 422)
    field = "completed_at" if completing else "started_at"
    if row[field] is not None:
        _require(row[field] == at, "timestamp_conflict")
        return dict(row)
    expected, target = ("in_progress", "completed") if completing else ("draft", "in_progress")
    _require(row.status == expected, "invalid_transition")
    if completing:
        _require(at >= row.started_at, "reversed_time", 422)
        ids = _fetal_ids(c, episode)
        outcomes = c.execute(sa.select(O).where(
            O.c.delivery_id == row.id, O.c.record_status == "current"
        ).order_by(O.c.id).with_for_update()).mappings().all()
        _require(len(outcomes) == len(ids) and {o.fetus_id for o in outcomes} == ids,
                 "outcomes_incomplete")
        _require({o.birth_order for o in outcomes} == set(range(1, len(ids) + 1)),
                 "invalid_birth_order")
        for o in outcomes:
            _require(o.simulation_only and o.outcome_code and o.outcome_code.strip(),
                     "outcome_code_required")
            _require(o.birth_at is not None and row.started_at <= o.birth_at <= at,
                     "invalid_birth_time")
        times = [o.birth_at for o in sorted(outcomes, key=lambda o: o.birth_order)]
        _require(times == sorted(times), "birth_order_time_conflict")
    with c.begin_nested():
        stmt = D.update().where(D.c.id == row.id, D.c.status == expected).values(
            status=target, **{field: at})
        return dict(c.execute(stmt.returning(D)).mappings().one())


def start_delivery(c, *, patient_id, pregnancy_id, delivery_id, started_at):
    return _transition(c, patient_id, pregnancy_id, delivery_id, started_at, False)


def complete_delivery(c, *, patient_id, pregnancy_id, delivery_id, completed_at):
    """Complete delivery documentation only. Pregnancy closure is separate."""
    return _transition(c, patient_id, pregnancy_id, delivery_id, completed_at, True)
