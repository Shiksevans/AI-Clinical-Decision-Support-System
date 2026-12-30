"""Register one simulated newborn per confirmed live birth, in the caller's transaction."""
from datetime import datetime, timezone
from uuid import uuid4

import sqlalchemy as sa

from app.models.birth import BirthDetails
from app.models.delivery import NewbornLink
from app.services.delivery_registration import D, EAT, F, O, P, _lock, _parents, _require

L = NewbornLink.__table__
B = BirthDetails.__table__


def register(c, mother, pregnancy, delivery, outcome, key, data):
    _parents(c, mother, pregnancy, key)
    d = _lock(c, D, D.c.id == delivery, D.c.patient_id == mother,
              D.c.pregnancy_id == pregnancy, D.c.simulation_only.is_(True))
    _require(d is not None, "delivery_not_found", 404)
    _require(d.status == "completed", "completed_delivery_required")
    o = _lock(c, O, O.c.id == outcome, O.c.delivery_id == delivery,
              O.c.patient_id == mother, O.c.pregnancy_id == pregnancy,
              O.c.simulation_only.is_(True))
    _require(o is not None and o.fetus_id == data.fetus_id, "outcome_not_found", 404)
    _require(o.record_status == "current" and o.outcome_code == "live_birth",
             "current_live_birth_required")
    _require(o.birth_at and d.started_at and d.completed_at and
             d.started_at <= o.birth_at <= d.completed_at <= datetime.now(timezone.utc),
             "invalid_birth_time")
    f = _lock(c, F, F.c.id == o.fetus_id, F.c.pregnancy_id == pregnancy)
    _require(f and f.simulation_only and f.status == "active", "invalid_fetal_identity")
    local = o.birth_at.astimezone(EAT)
    profile = dict(first_name=data.first_name, last_name=data.last_name,
                   sex=data.sex, date_of_birth=local.date())
    link = _lock(c, L, L.c.maternal_patient_id == mother, L.c.idempotency_key == key)
    if link:
        _require(link.record_status == "current" and link.simulation_only and
                 link.birth_outcome_id == outcome and link.linked_by == data.linked_by,
                 "request_conflict")
        patient = _lock(c, P, P.c.id == link.newborn_patient_id)
        _require(patient and all(patient[k] == v for k, v in profile.items()), "request_conflict")
        return link, False
    # Never silently replace a historical link and create a second patient.
    _require(not c.scalar(sa.select(L.c.id).where(L.c.birth_outcome_id == outcome)),
             "newborn_link_history_exists")
    with c.begin_nested():
        child = c.scalar(P.insert().values(**profile, is_active=True,
                         medical_record_number="SIM-NB-" + uuid4().hex[:22].upper()).returning(P.c.id))
        c.execute(B.insert().values(patient_id=child, local_birth_time=local.time(),
                                    utc_offset_minutes=180))
        stmt = L.insert().values(maternal_patient_id=mother, birth_outcome_id=outcome,
                                newborn_patient_id=child, linked_by=data.linked_by,
                                idempotency_key=key, simulation_only=True)
        return c.execute(stmt.returning(L)).mappings().one(), True
