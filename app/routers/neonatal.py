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


from typing import Literal
from app.models.neonatal import care_events

CARE = PATH.removesuffix("/observations") + "/care"


class CareEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["admit","care","transfer","discharge","void"]
    simulation_only: StrictBool
    expected_version: StrictInt
    at_time: AwareDatetime
    recorded_by: str
    notes: str
    location: str | None = None
    feeding: str | None = None
    follow_up: AwareDatetime | None = None
    target: UUID | None = None

    @field_validator("at_time","follow_up",mode="before")
    @classmethod
    def iso_only(cls,v):
        if v is not None and (not isinstance(v,str) or "T" not in v):
            raise ValueError("Use an ISO date and time with offset")
        return v

    @field_validator("recorded_by","notes","location","feeding")
    @classmethod
    def valid_text(cls,v,info):
        limit={"recorded_by":120,"notes":2000,"location":160,"feeding":500}[info.field_name]
        if v is not None and (not v or len(v)>limit or chr(0) in v):
            raise ValueError("Check text or length")
        return v


def care_state(events):
    removed={e["target"] for e in events if e["kind"]=="void"}
    active=[e for e in events if e["kind"]!="void" and e["id"] not in removed]
    location=next((e["location"] for e in reversed(active) if e["location"]),None)
    last=active[-1] if active else None
    status="unadmitted" if not last else "discharged" if last["kind"]=="discharge" else "admitted"
    return status,location,last


def check_event(events,entry,birth,now):
    status,location,last=care_state(events)
    if not entry.simulation_only or not birth<=entry.at_time<=now:
        raise HTTPException(422,"Check simulation and event time")
    if entry.expected_version!=len(events):
        raise HTTPException(409,"History changed. Reload care.")
    if bool(entry.location)!=(entry.kind in ("admit","transfer","discharge")):
        raise HTTPException(422,"Check destination")
    if entry.follow_up and (entry.kind!="discharge" or entry.follow_up<=entry.at_time):
        raise HTTPException(422,"Follow-up must be after discharge")
    if last and entry.at_time<last["at_time"]:
        raise HTTPException(422,"Time precedes latest active entry")
    if entry.kind=="void":
        if not last or entry.target!=last["id"] or entry.feeding:
            raise HTTPException(409,"Only the latest active entry can be corrected")
        return
    if entry.target or (entry.kind=="transfer" and location and entry.location.casefold()==location.casefold()):
        raise HTTPException(422,"Check target or transfer location")
    if status=="discharged" or (status=="unadmitted")!=(entry.kind=="admit"):
        raise HTTPException(409,"Invalid care transition")


def care_rows(db,link):
    return [dict(r) for r in db.execute(sa.select(care_events).where(
        care_events.c.link_id==link).order_by(care_events.c.seq)).mappings()]


@router.get(CARE)
def care_history(patient_id:UUID,episode_id:UUID,delivery_id:UUID,outcome_id:UUID,child_id:UUID,
                 response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    link=owner(db,patient_id,episode_id,delivery_id,outcome_id,child_id,False)
    events=care_rows(db,link.id)
    status,location,last=care_state(events)
    return dict(child_id=child_id,outcome_id=outcome_id,simulation_only=True,status=status,
                location=location,version=len(events),items=events,last=last)


@router.post(CARE,status_code=201)
def append_care(patient_id:UUID,episode_id:UUID,delivery_id:UUID,outcome_id:UUID,child_id:UUID,
                payload:CareEntry,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not key.int:
        raise HTTPException(422,"Missing request identity")
    try:
        with db.begin():
            link=owner(db,patient_id,episode_id,delivery_id,outcome_id,child_id,True)
            events=care_rows(db,link.id)
            values=dict(id=key,link_id=link.id,seq=payload.expected_version+1,
                        **payload.model_dump(exclude={"expected_version"}))
            old=next((e for e in events if e["id"]==key),None)
            if old:
                if old!=values:
                    raise HTTPException(409,"Request identity conflict")
                response.status_code=200
            else:
                check_event(events,payload,link.birth_at,datetime.now(timezone.utc))
                db.execute(care_events.insert().values(**values))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Care entry rejected") from exc
    return dict(id=key,child_id=child_id,outcome_id=outcome_id,simulation_only=True)


from app.models.neonatal import maternal_events

MATERNAL = "/{episode_id}/deliveries/{delivery_id}/postpartum/care"


def maternal_owner(db, patient_id, episode_id, delivery_id, writing):
    d,p=DeliveryEpisode.__table__,Patient.__table__
    stmt=sa.select(d.c.completed_at,d.c.status,p.c.is_active).select_from(
        d.join(p,d.c.patient_id==p.c.id)).where(
        d.c.patient_id==patient_id,d.c.pregnancy_id==episode_id,d.c.id==delivery_id,
        d.c.simulation_only,d.c.completed_at.is_not(None))
    row=db.execute(stmt.with_for_update() if writing else stmt).one_or_none()
    if not row or row.status not in ("completed","entered_in_error"):
        raise HTTPException(404,"Completed simulated delivery unavailable")
    if writing and (not row.is_active or row.status!="completed"):
        raise HTTPException(409,"Historical or inactive record")
    return row


def maternal_rows(db,delivery_id):
    return [dict(r) for r in db.execute(sa.select(maternal_events).where(
        maternal_events.c.delivery_id==delivery_id).order_by(maternal_events.c.seq)).mappings()]


def family_snapshot(db,patient_id,episode_id,delivery_id):
    o,l=BirthOutcome.__table__,NewbornLink.__table__
    query=sa.select(o.c.birth_order,l.c.id.label("registration")).select_from(
        o.outerjoin(l,sa.and_(l.c.birth_outcome_id==o.c.id,l.c.record_status=="current",
                             l.c.maternal_patient_id==patient_id,l.c.simulation_only))).where(
        o.c.patient_id==patient_id,o.c.pregnancy_id==episode_id,o.c.delivery_id==delivery_id,
        o.c.simulation_only,o.c.record_status=="current",o.c.outcome_code=="live_birth").order_by(o.c.birth_order)
    children=[]
    for row in db.execute(query):
        status="unregistered"
        if row.registration:
            status,_,_=care_state(care_rows(db,row.registration))
        children.append(dict(order=row.birth_order,status=status))
    return children


@router.get(MATERNAL)
def maternal_history(patient_id:UUID,episode_id:UUID,delivery_id:UUID,response:Response,
                     db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    parent=maternal_owner(db,patient_id,episode_id,delivery_id,False)
    events=maternal_rows(db,delivery_id)
    status,location,last=care_state(events)
    historical=parent.status!="completed"
    return dict(patient_id=patient_id,pregnancy_id=episode_id,delivery_id=delivery_id,
                historical=historical,simulation_only=True,status=status,location=location,
                children=[] if historical else family_snapshot(db,patient_id,episode_id,delivery_id),
                version=len(events),items=events,last=last)


@router.post(MATERNAL,status_code=201)
def maternal_append(patient_id:UUID,episode_id:UUID,delivery_id:UUID,payload:CareEntry,
                    response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not key.int:
        raise HTTPException(422,"Missing request identity")
    try:
        with db.begin():
            parent=maternal_owner(db,patient_id,episode_id,delivery_id,True)
            events=maternal_rows(db,delivery_id)
            values=dict(id=key,delivery_id=delivery_id,seq=payload.expected_version+1,
                        **payload.model_dump(exclude={"expected_version"}))
            old=next((e for e in events if e["id"]==key),None)
            if old:
                if old!=values:
                    raise HTTPException(409,"Request identity conflict")
                response.status_code=200
            else:
                check_event(events,payload,parent.completed_at,datetime.now(timezone.utc))
                db.execute(maternal_events.insert().values(**values))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Care entry rejected") from exc
    return dict(id=key,patient_id=patient_id,pregnancy_id=episode_id,delivery_id=delivery_id,simulation_only=True)


from app.models.neonatal import follow_events

FOLLOW = "/{episode_id}/deliveries/{delivery_id}/followups"


class FollowChange(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    subject: Literal["mother","newborn"]
    discharge_id: UUID
    version: StrictInt
    action: Literal["schedule","reschedule","cancel","miss","complete"]
    due: AwareDatetime | None = None
    recorded_by: str
    notes: str
    simulation_only: StrictBool

    @field_validator("due",mode="before")
    @classmethod
    def iso(cls,v):
        if v is not None and (not isinstance(v,str) or "T" not in v):
            raise ValueError("Use an ISO timestamp with offset")
        return v

    @field_validator("recorded_by","notes")
    @classmethod
    def text(cls,v,info):
        if not v or chr(0) in v or len(v)>(120 if info.field_name=="recorded_by" else 2000):
            raise ValueError("Invalid text")
        return v


def follow_state(initial,events,now):
    event=events[-1] if events else None
    due=event["due"] if event else initial
    terminal={"miss":"missed","complete":"completed","cancel":"cancelled"}
    if event and event["action"] in terminal:
        return terminal[event["action"]],due
    if not due:
        return "unscheduled",None
    return ("overdue" if due<=now else "upcoming"),due


def follow_family(db,patient_id,episode_id,delivery_id,now):
    o,l=BirthOutcome.__table__,NewbornLink.__table__
    people=[("mother","Mother",maternal_rows(db,delivery_id))]
    stmt=sa.select(o.c.birth_order,l.c.id.label("registration")).select_from(
        o.outerjoin(l,sa.and_(l.c.birth_outcome_id==o.c.id,l.c.record_status=="current",
                             l.c.maternal_patient_id==patient_id,l.c.simulation_only))).where(
        o.c.patient_id==patient_id,o.c.pregnancy_id==episode_id,o.c.delivery_id==delivery_id,
        o.c.simulation_only,o.c.record_status=="current",o.c.outcome_code=="live_birth").order_by(o.c.birth_order)
    for person in db.execute(stmt).all():
        people.append(("newborn",f"Baby {person.birth_order}",
                       care_rows(db,person.registration) if person.registration else None))
    result=[]
    for subject,label,rows in people:
        status,_,last=care_state(rows or [])
        if status!="discharged":
            result.append(dict(subject=subject,label=label,status="unregistered" if rows is None else "awaiting",
                               discharge_id=None,due=None,version=0,events=[],initial=None))
            continue
        col=follow_events.c.maternal_id if subject=="mother" else follow_events.c.newborn_id
        events=[dict(x) for x in db.execute(sa.select(follow_events).where(
            col==last["id"]).order_by(follow_events.c.seq)).mappings()]
        state,due=follow_state(last["follow_up"],events,now)
        result.append(dict(subject=subject,label=label,discharge_id=last["id"],initial=last["follow_up"],
                           due=due,status=state,events=events,version=len(events)))
    return result


@router.get(FOLLOW)
def list_followups(patient_id:UUID,episode_id:UUID,delivery_id:UUID,response:Response,
                   db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    parent=maternal_owner(db,patient_id,episode_id,delivery_id,False)
    if parent.status!="completed":
        raise HTTPException(409,"Delivery is historical")
    now=datetime.now(timezone.utc)
    return dict(patient_id=patient_id,pregnancy_id=episode_id,delivery_id=delivery_id,
                simulation_only=True,as_of=now,people=follow_family(db,patient_id,episode_id,delivery_id,now))


def appointment_due(person,change,now):
    if change.version!=person["version"]:
        raise HTTPException(409,"History changed. Refresh follow-ups.")
    allowed={"upcoming":["reschedule","cancel","complete"],"overdue":["reschedule","cancel","complete","miss"],
             "unscheduled":["schedule"],"missed":["schedule"],"completed":["schedule"],"cancelled":["schedule"]}
    if change.action not in allowed.get(person["status"],[]):
        raise HTTPException(409,"Action unavailable for this appointment")
    if change.action in ("schedule","reschedule"):
        if not change.due or change.due<=now or change.due==person["due"]:
            raise HTTPException(422,"Choose a different future time")
        return change.due
    if change.due is not None:
        raise HTTPException(422,"Unexpected replacement date")
    return person["due"]


@router.post(FOLLOW,status_code=201)
def change_followup(patient_id:UUID,episode_id:UUID,delivery_id:UUID,payload:FollowChange,
                    response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not key.int or not payload.simulation_only:
        raise HTTPException(422,"Simulation and request identity required")
    try:
        with db.begin():
            maternal_owner(db,patient_id,episode_id,delivery_id,True)
            now=datetime.now(timezone.utc)
            people=follow_family(db,patient_id,episode_id,delivery_id,now)
            person=next((x for x in people if x["subject"]==payload.subject and
                         x["discharge_id"]==payload.discharge_id),None)
            if not person:
                raise HTTPException(404,"Current discharge unavailable")
            old=next((e for e in person["events"] if e["id"]==key),None)
            if old:
                proposed=old["due"] if old["action"] in ("schedule","reschedule") else None
                if (old["seq"],old["action"],old["notes"],old["recorded_by"],proposed)!=(
                        payload.version+1,payload.action,payload.notes,payload.recorded_by,payload.due):
                    raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:
                due=appointment_due(person,payload,now)
                mother=payload.subject=="mother"
                db.execute(follow_events.insert().values(id=key,seq=payload.version+1,action=payload.action,
                    maternal_id=payload.discharge_id if mother else None,
                    newborn_id=None if mother else payload.discharge_id,due=due,recorded_at=now,
                    recorded_by=payload.recorded_by,notes=payload.notes,simulation_only=True))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Conflicting appointment update") from exc
    return dict(id=key,discharge_id=payload.discharge_id,subject=payload.subject,simulation_only=True)
