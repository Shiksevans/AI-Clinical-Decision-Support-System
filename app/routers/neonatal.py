"""Simulation-only neonatal documentation. No scoring or clinical interpretation."""
from datetime import datetime, timezone, timedelta
from uuid import UUID
import math
import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Response, Query
from pydantic import BaseModel, ConfigDict, AwareDatetime, StrictBool, StrictInt, field_validator
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.neonatal import observations as records
from app.models.delivery import DeliveryEpisode, BirthOutcome, NewbornLink
from app.models.patient import Patient
from app.models.ward_catalog import CATALOG

router = APIRouter(tags=["Neonatal simulation"])
PATH = "/{episode_id}/deliveries/{delivery_id}/outcomes/{outcome_id}/newborn/{child_id}/observations"
codes = "heart_rate respiratory_rate oxygen_saturation body_temperature neonatal_weight recumbent_length head_circumference feeding_method feeding_tolerance grunting retractions nasal_flaring apnoea neonatal_tone oral_intake enteral_intake urine_output stool_output breastfeeding_duration".split()
definitions = {r["code"]:r for r in CATALOG if r["revision"] == 1 and r["code"] in codes}
if set(definitions) != set(codes):
    raise RuntimeError("Neonatal catalogue mismatch")


class Panel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    simulation_only: StrictBool
    observed_at: AwareDatetime
    recorded_by: str
    readings: dict[str, object]

    @field_validator("simulation_only")
    @classmethod
    def simulated(cls,v):
        if not v:
            raise ValueError("Simulation only")
        return v

    @field_validator("recorded_by")
    @classmethod
    def recorder(cls,v):
        if not 1 <= len(v) <= 120 or "\x00" in v:
            raise ValueError("Invalid recorder")
        return v

    @field_validator("readings")
    @classmethod
    def measurements(cls,v):
        if not v or not set(v) <= definitions.keys():
            raise ValueError("Select supported measurements")
        result = {}
        for code,value in v.items():
            definition = definitions[code]
            if definition["kind"] == "number":
                if type(value) not in (int,float) or abs(value)>1e15 or not math.isfinite(value):
                    raise ValueError("Invalid numeric representation")
                if (value < 0 and code != "body_temperature") or (definition["unit"]=="%" and value>100):
                    raise ValueError("Invalid measurement")
            else:
                if not isinstance(value,str) or not 1<=len(value.strip())<=250 or "\x00" in value:
                    raise ValueError("Invalid text")
                value=value.strip()
            result[code]=dict(value=value,unit=definition["unit"],revision=1)
        return result



APGAR = ("apgar_appearance", "apgar_pulse", "apgar_grimace", "apgar_activity", "apgar_respiration")
MINUTE = "minutes_after_birth"


class Apgar(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    simulation_only: StrictBool
    recorded_by: str
    minutes_after_birth: StrictInt
    components: dict[str, StrictInt]

    @field_validator("simulation_only")
    @classmethod
    def simulation(cls, value):
        if not value:
            raise ValueError("Simulation only")
        return value

    @field_validator("recorded_by")
    @classmethod
    def recorder(cls, value):
        return Panel.recorder(value)

    @field_validator("minutes_after_birth")
    @classmethod
    def minute(cls, value):
        if value not in (1, 5, 10, 15, 20):
            raise ValueError("Unsupported time point")
        return value

    @field_validator("components")
    @classmethod
    def components_complete(cls, values):
        if set(values) != set(APGAR) or any(n not in (0, 1, 2) for n in values.values()):
            raise ValueError("Enter all five components as integers from 0 to 2")
        return values

    def stored(self, birth):
        readings = {k:dict(value=self.components[k],unit="1",revision=1) for k in APGAR}
        readings[MINUTE] = dict(value=self.minutes_after_birth,unit="min",revision=1)
        return dict(recorded_by=self.recorded_by,simulation_only=True,readings=readings,
                    observed_at=birth+timedelta(minutes=self.minutes_after_birth))


def render_item(row):
    item = dict(row)
    readings = item["readings"]
    if MINUTE in readings:
        item["apgar_total"] = sum(readings[k]["value"] for k in APGAR)
    return item


def owner(db, patient_id, episode_id, delivery_id, outcome_id, child_id, writing):
    d,o,l,p = [m.__table__ for m in (DeliveryEpisode,BirthOutcome,NewbornLink,Patient)]
    query = sa.select(l.c.id,o.c.birth_at,p.c.is_active).select_from(
        d.join(o,d.c.id==o.c.delivery_id).join(l,l.c.birth_outcome_id==o.c.id).join(p,p.c.id==l.c.newborn_patient_id)
    ).where(d.c.patient_id==patient_id,d.c.pregnancy_id==episode_id,d.c.id==delivery_id,
            d.c.status=="completed",o.c.id==outcome_id,o.c.record_status=="current",
            o.c.outcome_code=="live_birth",l.c.record_status=="current",l.c.maternal_patient_id==patient_id,
            p.c.id==child_id,l.c.simulation_only,o.c.simulation_only,d.c.simulation_only)
    if writing:
        db.execute(sa.select(d.c.id).where(d.c.id==delivery_id,d.c.patient_id==patient_id,
                   d.c.pregnancy_id==episode_id).with_for_update())
        query=query.with_for_update()
    row=db.execute(query).one_or_none()
    if not row or not row.birth_at:
        raise HTTPException(404,"Current newborn link unavailable")
    if writing and not row.is_active:
        raise HTTPException(409,"Inactive newborn")
    return row


@router.post(PATH,status_code=201)
def save(patient_id:UUID,episode_id:UUID,delivery_id:UUID,outcome_id:UUID,child_id:UUID,
         payload:Panel | Apgar,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    try:
        with db.begin():
            row=owner(db,patient_id,episode_id,delivery_id,outcome_id,child_id,True)
            stored=payload.stored(row.birth_at) if isinstance(payload,Apgar) else payload.model_dump()
            if not key.int or not row.birth_at<=stored["observed_at"]<=datetime.now(timezone.utc):
                raise HTTPException(422,"Check request ID and observation time")
            values=dict(id=key,link_id=row.id,**stored)
            existing=db.execute(sa.select(records).where(records.c.id==key)).mappings().one_or_none()
            if existing:
                if dict(existing)!=values:
                    raise HTTPException(409,"Request identity conflict")
                response.status_code=200
            else:
                if isinstance(payload,Apgar):
                    previous=db.scalar(sa.select(records.c.id).where(
                        records.c.link_id==row.id,records.c.observed_at==stored["observed_at"],
                        records.c.readings[MINUTE]["value"].as_integer()==payload.minutes_after_birth))
                    if previous is not None:
                        raise HTTPException(409,"Assessment already recorded for this minute")
                db.execute(records.insert().values(**values))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Observation rejected") from exc
    return dict(id=key,child_id=child_id,outcome_id=outcome_id,simulation_only=True,created=existing is None)


@router.get(PATH)
def history(patient_id:UUID,episode_id:UUID,delivery_id:UUID,outcome_id:UUID,child_id:UUID,
            response:Response,page:int=Query(1,ge=1,le=1000000),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    row=owner(db,patient_id,episode_id,delivery_id,outcome_id,child_id,False)
    items=db.execute(sa.select(records).where(records.c.link_id==row.id)
        .order_by(records.c.observed_at.desc(),records.c.id.desc()).limit(11).offset(10*(page-1))).mappings().all()
    return dict(child_id=child_id,outcome_id=outcome_id,simulation_only=True,more=len(items)>10,
                fields=[definitions[k] for k in codes],items=[render_item(i) for i in items[:10]])
