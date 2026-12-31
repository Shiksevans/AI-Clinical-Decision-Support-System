"""Read-only roster and transactional simulation bed movements."""
from typing import Literal
from uuid import UUID
import sqlalchemy as sa
from sqlalchemy.orm import Session
from fastapi import APIRouter,Depends,Header,HTTPException,Response
from pydantic import BaseModel,ConfigDict,StrictBool,StrictInt,field_validator
from app.database import get_db
from app.models import Patient
from app.models.ward_admissions import beds,moves,occupancy,bed_events

router=APIRouter(prefix="/hospital",tags=["Simulation wards"])
patients=Patient.__table__


class Movement(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    patient_id:UUID
    action:Literal["admit","transfer","discharge"]
    version:StrictInt
    origin:str|None
    destination:str|None
    reason:str
    recorded_by:str
    simulation_only:StrictBool

    @field_validator("recorded_by","reason","origin","destination")
    @classmethod
    def text(cls,value,info):
        if value is not None and (not value or chr(0) in value or len(value)>{"reason":500,"recorded_by":120}.get(info.field_name,16)):
            raise ValueError("Invalid text")
        return value


@router.get("/wards")
def census(response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    latest=sa.select(bed_events).distinct(bed_events.c.code).order_by(bed_events.c.code,bed_events.c.seq.desc()).subquery()
    bed_rows=db.execute(sa.select(beds,sa.func.coalesce(latest.c.state,"available").label("state"),
        sa.func.coalesce(latest.c.seq,0).label("version"),latest.c.reason,latest.c.recorder,latest.c.changed)
        .select_from(beds.outerjoin(latest,latest.c.code==beds.c.code)).order_by(beds.c.code)).mappings().all()
    activity={}
    day=lambda col:sa.cast(sa.func.timezone("Africa/Nairobi",col),sa.Date)
    for action,src,dest in db.execute(sa.select(moves.c.action,moves.c.origin,moves.c.destination).where(day(moves.c.at_time)==day(sa.func.now()))):
        def inc(code,key):
            unit=code.split("-")[0]
            stats=activity.setdefault(unit,dict(admit=0,incoming=0,outgoing=0,discharge=0,internal=0))
            stats[key]+=1
        if action=="transfer":
            if src.split("-")[0]==dest.split("-")[0]:inc(src,"internal")
            else:
                inc(src,"outgoing")
                inc(dest,"incoming")
        else:inc(src or dest,action)
    versions=sa.select(moves.c.patient_id,sa.func.max(moves.c.seq).label("version")).group_by(moves.c.patient_id).subquery()
    q=sa.select(patients.c.id,patients.c.first_name,patients.c.last_name,patients.c.medical_record_number,
        patients.c.sex,patients.c.date_of_birth,patients.c.is_active,occupancy.c.bed,occupancy.c.admitted_at,occupancy.c.moved_at,
        sa.func.coalesce(versions.c.version,0).label("version")).select_from(
        patients.outerjoin(occupancy,occupancy.c.patient_id==patients.c.id)
        .outerjoin(versions,versions.c.patient_id==patients.c.id)).order_by(patients.c.last_name,patients.c.first_name,patients.c.id)
    people=[dict(x) for x in db.execute(q).mappings()]
    today=dict(admit=0,transfer=0,discharge=0)
    for action,n in db.execute(sa.select(moves.c.action,sa.func.count()).where(
            sa.cast(sa.func.timezone("Africa/Nairobi",moves.c.at_time),sa.Date)==
            sa.cast(sa.func.timezone("Africa/Nairobi",sa.func.now()),sa.Date)).group_by(moves.c.action)):
        today[action]=n
    # Count stored OPEN alerts only when the existing schema exposes ownership.
    counts=None
    cols={r[0] for r in db.execute(sa.text("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='clinical_alerts'"))}
    if {"patient_id","status"}<=cols:
        counts=dict(db.execute(sa.text("SELECT patient_id,count(*) FROM clinical_alerts WHERE upper(status::text)='OPEN' GROUP BY patient_id")).all())
    elif {"observation_id","status"}<=cols:
        counts=dict(db.execute(sa.text("SELECT o.patient_id,count(*) FROM clinical_alerts a JOIN clinical_observations o ON o.id=a.observation_id WHERE upper(a.status::text)='OPEN' GROUP BY o.patient_id")).all())
    for p in people:
        p["alerts"]=None if counts is None else counts.get(p["id"],0)
    return dict(activity=activity,beds=[dict(b) for b in bed_rows],people=people,today=today,simulation_only=True)


@router.get("/movements/{patient_id}")
def history(patient_id:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    items=db.execute(sa.select(moves).where(moves.c.patient_id==patient_id).order_by(moves.c.seq.desc())).mappings()
    return dict(patient_id=patient_id,items=[dict(x) for x in items],simulation_only=True)


@router.post("/movements",status_code=201)
def move(payload:Movement,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not payload.simulation_only or not key.int or payload.version<0:
        raise HTTPException(422,"Check simulation mode, version and request ID")
    a=payload.action
    if (a=="admit")!=(payload.origin is None) or (a=="discharge")!=(payload.destination is None) or payload.origin==payload.destination:
        raise HTTPException(422,"Check source and destination")
    data=dict(payload.model_dump(exclude={"version"}),id=key,seq=payload.version+1)
    try:
        with db.begin():
            active=db.scalar(sa.select(patients.c.is_active).where(patients.c.id==payload.patient_id).with_for_update())
            if active is None:raise HTTPException(404,"Patient unavailable")
            old=db.execute(sa.select(moves).where(moves.c.id==key)).mappings().one_or_none()
            if old:
                if any(old[k]!=v for k,v in data.items()):raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:
                if not active and a!="discharge":raise HTTPException(409,"Inactive patient")
                if payload.destination and not db.scalar(sa.select(beds.c.code).where(beds.c.code==payload.destination)):
                    raise HTTPException(422,"Unknown bed")
                db.execute(moves.insert().values(**data))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Bed or admission changed. Refresh wards before retrying.") from exc
    return dict(id=key,patient_id=payload.patient_id,simulation_only=True)

class BedUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    version:StrictInt
    state:Literal["available","cleaning","maintenance","reserved"]
    recorder:str
    reason:str
    simulation_only:StrictBool


@router.post("/beds/{code}",status_code=201)
def set_state(code:str,payload:BedUpdate,db:Session=Depends(get_db)):
    if not payload.simulation_only or not 0<=payload.version<2147483647 or not 1<=len(payload.recorder)<=120 or not 1<=len(payload.reason)<=500 or chr(0) in payload.reason+payload.recorder+code:
        raise HTTPException(422,"Check simulation mode, recorder, reason and version")
    try:
        with db.begin():
            if not db.scalar(sa.select(beds.c.code).where(beds.c.code==code).with_for_update()):
                raise HTTPException(404,"Unknown bed")
            db.execute(bed_events.insert().values(code=code,seq=payload.version+1,**payload.model_dump(exclude={"version"})))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Bed occupied or status changed. Refresh and review.") from exc
    return dict(code=code,state=payload.state,version=payload.version+1,simulation_only=True)
