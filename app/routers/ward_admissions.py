from fastapi import Request
"""Read-only roster and transactional simulation bed movements."""
from typing import Literal
from uuid import UUID
import sqlalchemy as sa
from sqlalchemy.orm import Session
from fastapi import APIRouter,Depends,Header,HTTPException,Response
from pydantic import BaseModel,ConfigDict,StrictBool,StrictInt,field_validator
from app.database import get_db
from app.models import Patient
from app.models.ward_admissions import beds,moves,occupancy,bed_events,capacity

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
    state:Literal["available","cleaning","maintenance","reserved","inactive"]
    recorder:str
    reason:str
    simulation_only:StrictBool


@router.post("/beds/{code}",status_code=201)
def set_state(request:Request,code:str,payload:BedUpdate,db:Session=Depends(get_db)):
    if not payload.simulation_only or not 0<=payload.version<2147483647 or not 1<=len(payload.recorder)<=120 or not 1<=len(payload.reason)<=500 or chr(0) in payload.reason+payload.recorder+code:
        raise HTTPException(422,"Check simulation mode, recorder, reason and version")
    try:
        with db.begin():
            if not db.scalar(sa.select(beds.c.code).where(beds.c.code==code).with_for_update()):
                raise HTTPException(404,"Unknown bed")
            previous=db.scalar(sa.select(bed_events.c.state).where(bed_events.c.code==code).order_by(bed_events.c.seq.desc()).limit(1))
            if "inactive" in (previous,payload.state):
                actor=actor_for(request,("Administrator",))
                if request.headers.get("X-Resources-Confirmed")!="yes":raise HTTPException(422,"Confirm resources")
                payload=payload.model_copy(update={"recorder":actor})
            db.execute(bed_events.insert().values(code=code,seq=payload.version+1,**payload.model_dump(exclude={"version"})))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Bed occupied or status changed. Refresh and review.") from exc
    return dict(code=code,state=payload.state,version=payload.version+1,simulation_only=True)


from datetime import date
from pydantic import AwareDatetime
from app.models.ward_admissions import nursing


class NursingEntry(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    patient_id:UUID
    movement:StrictInt
    version:StrictInt
    kind:Literal["assign","note","task","observation","sbar","complete","cancel"]
    shift:Literal["Morning","Afternoon","Night"]
    day:date
    author:str
    body:str
    background:str|None=None
    assessment:str|None=None
    recommendation:str|None=None
    due:AwareDatetime|None=None
    target:UUID|None=None
    simulation_only:StrictBool

    @field_validator("author","body","background","assessment","recommendation")
    @classmethod
    def text(cls,v,info):
        if v is not None and (not v or chr(0) in v or len(v)>(100 if info.field_name=="author" else 2000)):
            raise ValueError("Enter valid text")
        return v


@router.get("/nursing/{patient_id}")
def nursing_log(patient_id:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    rows=db.execute(sa.select(nursing,moves.c.destination.label("bed")).select_from(
        nursing.join(moves,sa.and_(moves.c.patient_id==nursing.c.patient_id,moves.c.seq==nursing.c.movement)))
        .where(nursing.c.patient_id==patient_id).order_by(nursing.c.seq.desc())).mappings()
    return dict(simulation_only=True,items=[dict(r) for r in rows])


@router.get("/station/{unit}")
def station(unit:str,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not unit.isascii() or not unit.isalnum() or len(unit)>16:raise HTTPException(422,"Invalid ward")
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    roster=db.execute(sa.text("""
        SELECT o.patient_id, o.bed, max(m.seq) AS movement,
          max(m.seq) FILTER (WHERE m.action='admit') AS admission,
          (SELECT coalesce(max(n.seq),0) FROM ward_nursing n WHERE n.patient_id=o.patient_id) AS version
        FROM ward_occupancy o JOIN ward_beds b ON b.code=o.bed JOIN ward_movements m ON m.patient_id=o.patient_id
        WHERE b.unit=:unit GROUP BY o.patient_id,o.bed ORDER BY o.bed
    """),dict(unit=unit)).mappings().all()
    events=db.execute(sa.text("""
        SELECT n.*,m.destination AS bed FROM ward_nursing n JOIN ward_movements m
          ON m.patient_id=n.patient_id AND m.seq=n.movement
        JOIN ward_occupancy o ON o.patient_id=n.patient_id JOIN ward_beds b ON b.code=o.bed
        WHERE b.unit=:unit AND n.movement >= (SELECT max(seq) FROM ward_movements a
          WHERE a.patient_id=n.patient_id AND a.action='admit') ORDER BY n.created DESC,n.seq DESC
    """),dict(unit=unit)).mappings().all()
    return dict(unit=unit,simulation_only=True,roster=[dict(r) for r in roster],items=[dict(r) for r in events])


@router.post("/nursing",status_code=201)
def record_nursing(payload:NursingEntry,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    fields=[payload.background,payload.assessment,payload.recommendation]
    if (not payload.simulation_only or not key.int or not 0<=payload.version<2147483647
        or not 0<payload.movement<2147483648 or (payload.kind in ("task","observation"))!=(payload.due is not None)
        or (payload.kind in ("complete","cancel"))!=(payload.target is not None)
        or (not all(fields) if payload.kind=="sbar" else any(fields))):
        raise HTTPException(422,"Check nursing entry fields")
    data=dict(payload.model_dump(exclude={"version"}),id=key,seq=payload.version+1)
    try:
        with db.begin():
            db.execute(sa.select(patients.c.id).where(patients.c.id==payload.patient_id).with_for_update())
            old=db.execute(sa.select(nursing).where(nursing.c.id==key)).mappings().one_or_none()
            if old:
                if any(old[k]!=v for k,v in data.items()):raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:db.execute(nursing.insert().values(**data))
    except sa.exc.IntegrityError as e:
        raise HTTPException(409,"Admission, task or record changed. Refresh the nursing station.") from e
    return dict(id=key,simulation_only=True)


from app.models.ward_admissions import med_log


class MedEvent(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    patient_id:UUID
    movement:StrictInt
    version:StrictInt
    simulation_only:StrictBool
    kind:Literal["order","allergy","retract","given","collected","withheld","refused","missed","cancelled"]
    author:str
    note:str
    agent:str|None=None
    route:str|None=None
    quantity:StrictInt|None=None
    target:UUID|None=None
    due:AwareDatetime|None=None

    @field_validator("author","note","agent","route")
    @classmethod
    def text(cls,v,info):
        if v is not None and (not v or chr(0) in v or len(v)>{"agent":80,"author":100,"route":50,"note":1000}[info.field_name]):
            raise ValueError("Check text")
        return v


def med_rows(db,ids):
    query=sa.select(med_log,moves.c.destination.label("bed")).select_from(med_log.join(moves,
        sa.and_(moves.c.patient_id==med_log.c.patient_id,moves.c.seq==med_log.c.movement))).where(
        med_log.c.patient_id.in_(ids)).order_by(med_log.c.created.desc(),med_log.c.seq.desc())
    rows=[dict(row) for row in db.execute(query).mappings()]
    issued={d["slot"]:dict(d) for d in db.execute(sa.select(dispenses).where(dispenses.c.patient_id.in_(ids))).mappings()}
    info={}
    for d in db.execute(sa.select(rx_events.c.detail).where(rx_events.c.patient_id.in_(ids)).order_by(rx_events.c.seq)).scalars():
        after=d.get("after")
        if after:
            for slot in after["slots"]:
                info.setdefault(slot,dict(daily_first=after.get("daily_first"),bd_second=after.get("bd_second"),dose_unit=after.get("dose_unit","demo units"),form=after.get("form"),duration=after.get("duration"),hours=after.get("hours"),count=after.get("count")))
    for row in rows:
        if row["kind"]=="order":
            row.update(info.get(str(row["id"]),{}))
            row["issue"]=issued.get(row["id"])
    return rows



@router.get("/emar/history/{patient_id}")
def med_history(patient_id:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    return dict(simulation_only=True,items=med_rows(db,[patient_id]))


@router.get("/emar/ward/{unit}")
def med_ward(unit:str,response:Response,db:Session=Depends(get_db)):
    if not unit.isascii() or not unit.isalnum() or len(unit)>16:raise HTTPException(422,"Check ward")
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    roster=[dict(r) for r in db.execute(sa.text("""
      SELECT o.patient_id,o.bed,max(m.seq) AS movement,max(m.seq) FILTER(WHERE action='admit') AS admission,
        (SELECT coalesce(max(seq),0) FROM ward_medication_log l WHERE l.patient_id=o.patient_id) AS version
      FROM ward_occupancy o JOIN ward_beds b ON b.code=o.bed JOIN ward_movements m ON m.patient_id=o.patient_id
      WHERE b.unit=:unit GROUP BY o.patient_id,o.bed ORDER BY o.bed"""),dict(unit=unit)).mappings()]
    start={p["patient_id"]:p["admission"] for p in roster}
    items=[r for r in med_rows(db,list(start)) if r["movement"]>=start[r["patient_id"]] or r["kind"] in ("allergy","retract")]
    return dict(unit=unit,roster=roster,items=items,simulation_only=True)


@router.post("/emar",status_code=201)
def med_save(payload:MedEvent,response:Response,request:Request,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    role=("Pharmacist",) if payload.kind=="collected" else ("Doctor",) if payload.kind in ("order","cancelled") else ("Nurse","Doctor") if payload.kind in ("allergy","retract") else ("Nurse",)
    payload=payload.model_copy(update={"author":actor_for(request,role)})
    root=payload.kind in ("order","allergy")
    if (not payload.simulation_only or not key.int or not 0<=payload.version<2147483647 or not 0<payload.movement<2147483648
        or root!=(payload.target is None) or root!=(payload.agent is not None)
        or (payload.kind=="order" and (payload.agent not in ("Demo A","Demo B","Demo C","Demo D")
            or not payload.route or not payload.due or not 1<=(payload.quantity or 0)<=999))
        or (payload.kind!="order" and any(v is not None for v in (payload.quantity,payload.route,payload.due)))):
        raise HTTPException(422,"Check simulation fields")
    data=dict(payload.model_dump(exclude={"version"}),id=key,seq=payload.version+1)
    try:
        with db.begin():
            db.execute(sa.select(patients.c.id).where(patients.c.id==payload.patient_id).with_for_update())
            old=db.execute(sa.select(med_log).where(med_log.c.id==key)).mappings().one_or_none()
            if old:
                if any(old[k]!=v for k,v in data.items()):raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:db.execute(med_log.insert().values(**data))
    except sa.exc.IntegrityError as e:
        raise HTTPException(409,"Check the time, admission and latest entry before retrying.") from e
    return dict(id=key,simulation_only=True)


import json
import secrets
from pathlib import Path
from datetime import timedelta,timezone
from uuid import uuid4
from fastapi import Request
from app.models.ward_admissions import rx_events


def role_keys():
    return json.loads((Path.home()/"WardLight_Training"/"medication-roles.json").read_text(encoding="utf8"))


def actor_for(request,allowed):
    token=request.headers.get("X-Ward-Key","")
    if token and token.isascii():
        for role,entry in role_keys().items():
            if role in allowed and secrets.compare_digest(token,entry["key"]):
                return role+" / "+entry["name"]
    raise HTTPException(403,"Use the training key for the required role")


CATALOGUE=('Amoxicillin', 'Ampicillin', 'Azithromycin', 'Cefalexin', 'Ceftriaxone', 'Ciprofloxacin', 'Doxycycline', 'Gentamicin', 'Metronidazole', 'Vancomycin', 'Paracetamol', 'Ibuprofen', 'Diclofenac', 'Fluconazole', 'Nystatin', 'Aciclovir', 'Oseltamivir', 'Amlodipine', 'Enalapril', 'Losartan', 'Metformin', 'Gliclazide', 'Ondansetron', 'Metoclopramide', 'Cetirizine', 'Loratadine', 'Omeprazole', 'Pantoprazole', 'Salbutamol', 'Ipratropium', 'Demo A', 'Demo B', 'Demo C', 'Demo D')


class Prescription(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    action:Literal["prescribe","modify","hold","resume","discontinue","renew","acknowledge","reconcile"]
    patient_id:UUID
    movement:StrictInt
    version:StrictInt
    revision:StrictInt
    reason:str
    simulation_only:StrictBool
    series:UUID|None=None
    agent:str|None=None
    dose_unit:str|None=None
    bd_second:str|None=None
    quantity:StrictInt|None=None
    route:str|None=None
    first:AwareDatetime|None=None
    form:str|None=None
    duration:StrictInt|None=None
    hours:StrictInt|None=None
    count:StrictInt|None=None


def rx_data(db,pid):
    events=[dict(e) for e in db.execute(sa.select(rx_events).where(rx_events.c.patient_id==pid).order_by(rx_events.c.seq)).mappings()]
    stay=db.scalar(sa.select(sa.func.max(moves.c.seq)).where(moves.c.patient_id==pid,moves.c.action=="admit"))
    log=med_rows(db,[pid])
    version=max((x["seq"] for x in log),default=0)
    revision=len(events)
    if not stay or not db.scalar(sa.select(occupancy.c.bed).where(occupancy.c.patient_id==pid)):
        return dict(events=events[::-1],courses=[],revision=revision,version=version)
    taken={str(x["target"]) for x in log if x["target"]}
    orders={str(x["id"]):x for x in log if x["movement"]>=stay and x["kind"]=="order"}
    courses={}
    grouped=set()
    for e in events:
        if e["movement"]<stay:continue
        d=e["detail"]
        if e["action"]=="reconcile":continue
        sid=d["series"]
        if e["action"]=="acknowledge":
            courses[sid]["ack"]=e["actor"]
        else:
            courses[sid]=dict(d["after"],series=sid,ack=None,change=e["action"],actor=e["actor"])
            grouped.update(d["after"]["slots"])
    for sid,x in orders.items():
        if sid not in grouped and sid not in taken:
            courses[sid]=dict(series=sid,agent=x["agent"],quantity=x["quantity"],route=x["route"],
                first=x["due"].isoformat(),hours=0,count=1,slots=[sid],state="active",ack=None,
                change="single order",actor=x["author"])
    for course in courses.values():
        course["pending"]=[k for k in course["slots"] if k in orders and k not in taken]
        if course["state"]=="active" and not course["pending"]:course["state"]="finished"
    return dict(events=events[::-1],courses=list(courses.values()),revision=revision,version=version)


@router.get("/prescriptions/{pid}")
def prescriptions(pid:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    return dict(rx_data(db,pid),patient_id=pid,simulation_only=True)


@router.post("/prescriptions",status_code=201)
def rx_save(payload:Prescription,request:Request,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    x=payload
    a=x.action
    actor=actor_for(request,("Nurse",) if a=="acknowledge" else ("Doctor",))
    if not x.simulation_only or not key.int or not 0<len(x.reason)<=1000 or chr(0) in x.reason or (x.series is None)!=(a in ("prescribe","reconcile")):
        raise HTTPException(422,"Check action, simulation, target and reason")
    schedule=a in ("prescribe","modify","resume","renew")
    if x.form is not None and (a not in ("prescribe","modify") or not 1<=len(x.form)<=50 or chr(0) in x.form):
        raise HTTPException(422,"Check product form")
    if x.bd_second is not None:
        import re
        if not schedule or x.hours!=0 or not x.first or not x.duration or x.duration%24 or not 24<=x.duration<=576 or x.count!=x.duration//12 or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",x.bd_second):
            raise HTTPException(422,"BD requires two daily times and 1 to 24 whole days")
        first=x.first.astimezone(timezone(timedelta(hours=3)))
        hour,minute=map(int,x.bd_second.split(":"))
        delta=hour*60+minute-first.hour*60-first.minute
        if delta<=0 or first.second or first.microsecond:
            raise HTTPException(422,"Choose a second time later on the same Nairobi day")
    if a in ("prescribe","modify"):
        if x.agent not in CATALOGUE or (x.agent.startswith("Demo ") and x.dose_unit not in (None,"demo units")):
            raise HTTPException(422,"Choose a listed medicine")
        if not x.agent.startswith("Demo ") and (x.dose_unit not in ("g","mg","micrograms","mL","units") or not x.form or not x.form.strip()):
            raise HTTPException(422,"Choose the unit and product form")
        if x.agent=="Ceftriaxone" and (x.route not in ("IV","IM") or x.dose_unit not in ("g","mg") or x.form!="Injection"):
            raise HTTPException(422,"Choose injection, IV or IM and a mass unit for this simulation")
    elif x.dose_unit is not None:
        raise HTTPException(422,"Unexpected dose unit")
    if not x.bd_second and x.duration is not None and (not schedule or not x.hours or x.hours<1 or not 1<=x.duration<=34560 or x.count!=(x.duration+x.hours-1)//x.hours):
        raise HTTPException(422,"Duration and interval do not match dose count")
    if schedule:
        if not x.first or not x.count or not 1<=x.count<=48 or x.hours is None or not 0<=x.hours<=720 or (x.count>1 and not x.hours and not x.bd_second):
            raise HTTPException(422,"Choose 1–48 slots and a whole-hour interval for repeated entries")
    elif any(v is not None for v in (x.first,x.count,x.hours)):raise HTTPException(422,"Unexpected schedule")
    if a in ("prescribe","modify"):
        if not x.agent or not x.quantity or not 1<=x.quantity<=999 or not x.route or len(x.route)>50 or chr(0) in x.route:
            raise HTTPException(422,"Check medication, route and units")
    elif any(v is not None for v in (x.agent,x.quantity,x.route)):raise HTTPException(422,"Unexpected order fields")
    pid=x.patient_id
    data=x.model_dump(mode="json")
    try:
        with db.begin():
            db.execute(sa.select(patients.c.id).where(patients.c.id==pid).with_for_update())
            prior=db.execute(sa.select(rx_events).where(rx_events.c.id==key)).mappings().one_or_none()
            if prior:
                if prior["request"]!=data or prior["actor"]!=actor:raise HTTPException(409,"Conflicting retry")
                response.status_code=200
                return dict(id=key,simulation_only=True)
            mv=db.scalar(sa.select(sa.func.max(moves.c.seq)).where(moves.c.patient_id==pid))
            snapshot=rx_data(db,pid)
            if mv!=x.movement or x.version!=snapshot["version"] or x.revision!=snapshot["revision"]:
                raise HTTPException(409,"Chart changed. Refresh and review.")
            courses=snapshot["courses"]
            old=next((r for r in courses if r["series"]==str(x.series)),None)
            if x.series and (not old or old["state"] not in {
                "modify":["active"],"hold":["active"],"discontinue":["active","held"],
                "resume":["held"],"renew":["active","finished"],"acknowledge":["active","held","finished","stopped"]
            }[a]):raise HTTPException(409,"Action unavailable")
            if a=="acknowledge" and (old["ack"] or old["change"]=="single order"):raise HTTPException(409,"No pending change")
            detail=dict(series=str(x.series),before=old)
            if a=="reconcile":
                detail=dict(reviewed=courses,medication_version=x.version)
            elif a!="acknowledge":
                seq=x.version
                def log(kind,**kw):
                    nonlocal seq
                    seq+=1
                    ident=uuid4()
                    db.execute(med_log.insert().values(id=ident,patient_id=pid,seq=seq,movement=mv,author=actor,
                        kind=kind,note=x.reason,simulation_only=True,**kw))
                    return str(ident)
                if a in ("hold","discontinue","modify"):
                    for slot in old["pending"]:log("cancelled",target=UUID(slot))
                new={k:old[k] for k in ("agent","quantity","route","first","count","hours","slots")} if old else {}
                if schedule:
                    if a in ("prescribe","modify"):new.update(agent=x.agent,quantity=x.quantity,route=x.route)
                    start=x.first.astimezone(timezone.utc)
                    if start<=db.scalar(sa.select(sa.func.clock_timestamp())):raise HTTPException(422,"Choose a future first slot")
                    if a=="renew" and start<=max(e["due"] for e in med_rows(db,[pid]) if str(e["id"]) in old["slots"]):
                        raise HTTPException(422,"Renewal must start after the last slot")
                    slots=list(old["slots"]) if a=="renew" else []
                    for i in range(x.count):
                        slots.append(log("order",agent=new["agent"],quantity=new["quantity"],route=new["route"],due=start+(timedelta(days=i//2,minutes=delta*(i%2)) if x.bd_second else timedelta(hours=i*x.hours))))
                    new.update(form=x.form or (old or {}).get("form"),duration=x.duration,first=start.isoformat(),count=x.count,hours=x.hours,slots=slots)
                if not schedule:
                    new.update(form=old.get("form"),duration=old.get("duration"))
                new["dose_unit"]=(x.dose_unit or "demo units") if a in ("prescribe","modify") else old.get("dose_unit","demo units")
                new["bd_second"]=x.bd_second if schedule else old.get("bd_second")
                new["category"]=next(k for k,v in {'Antibiotics': ['Amoxicillin', 'Ampicillin', 'Azithromycin', 'Cefalexin', 'Ceftriaxone', 'Ciprofloxacin', 'Doxycycline', 'Gentamicin', 'Metronidazole', 'Vancomycin'], 'Analgesics': ['Paracetamol', 'Ibuprofen', 'Diclofenac'], 'Antifungals': ['Fluconazole', 'Nystatin'], 'Antivirals': ['Aciclovir', 'Oseltamivir'], 'Antihypertensives': ['Amlodipine', 'Enalapril', 'Losartan'], 'Antidiabetics': ['Metformin', 'Gliclazide'], 'Antiemetics': ['Ondansetron', 'Metoclopramide'], 'Antihistamines': ['Cetirizine', 'Loratadine'], 'Gastrointestinal': ['Omeprazole', 'Pantoprazole'], 'Bronchodilators': ['Salbutamol', 'Ipratropium'], 'Training placeholders': ['Demo A', 'Demo B', 'Demo C', 'Demo D']}.items() if new["agent"] in v)
                new["daily_first"]=x.first.astimezone(timezone(timedelta(hours=3))).strftime("%H:%M") if schedule else old.get("daily_first")
                new["state"]={"hold":"held","discontinue":"stopped"}.get(a,"active")
                detail.update(series=str(x.series or new["slots"][0]),after=new)
            db.execute(rx_events.insert().values(id=key,patient_id=pid,movement=mv,seq=x.revision+1,action=a,
                actor=actor,reason=x.reason,request=data,detail=detail,simulation_only=True))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Chart or admission changed. Refresh.") from exc
    except OverflowError as exc:raise HTTPException(422,"Schedule outside date range") from exc
    return dict(id=key,simulation_only=True)


from app.models.ward_admissions import dispenses


class Issue(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    patient_id:UUID
    movement:StrictInt
    slot:UUID
    batch:str
    simulation_only:StrictBool


@router.post("/pharmacy",status_code=201)
def pharmacy_issue(payload:Issue,request:Request,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    actor=actor_for(request,("Pharmacist",))
    if not key.int or not payload.simulation_only or not 0<payload.movement<2147483648 or not 1<=len(payload.batch)<=80 or chr(0) in payload.batch:
        raise HTTPException(422,"Check batch and simulation details")
    values=dict(payload.model_dump(),id=key,pharmacist=actor)
    try:
        with db.begin():
            db.execute(sa.select(patients.c.id).where(patients.c.id==payload.patient_id).with_for_update())
            old=db.execute(sa.select(dispenses).where(dispenses.c.id==key)).mappings().one_or_none()
            if old:
                if any(old[k]!=v for k,v in values.items()):raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:
                db.execute(dispenses.insert().values(**values))
                consume48(db,payload,key,actor)
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Order already issued or no longer available. Refresh the queue.") from exc
    return dict(id=key,slot=payload.slot,simulation_only=True)


@router.get("/pharmacy")
def pharmacy_queue(response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    roster=[dict(r) for r in db.execute(sa.text("""
      SELECT o.patient_id AS id,o.bed,b.unit,b.label,p.first_name,p.last_name,p.medical_record_number,p.is_active,
       max(m.seq) AS version,max(m.seq) FILTER(WHERE action='admit') AS admission,
       (SELECT coalesce(max(seq),0) FROM ward_medication_log l WHERE l.patient_id=o.patient_id) AS chart_version
      FROM ward_occupancy o JOIN ward_beds b ON b.code=o.bed JOIN ward_movements m ON m.patient_id=o.patient_id
      JOIN patients p ON p.id=o.patient_id GROUP BY o.patient_id,o.bed,b.unit,b.label,p.id ORDER BY o.bed""")).mappings()]
    starts={p["id"]:p["admission"] for p in roster}
    rows=med_rows(db,list(starts))
    taken={r["target"] for r in rows if r["target"]}
    queue=[r for r in rows if r["kind"]=="order" and r["id"] not in taken and r["movement"]>=starts[r["patient_id"]]]
    allergies=[r for r in rows if r["kind"]=="allergy" and r["id"] not in taken]
    units=[dict(unit=u,label=l,outpatient=u.startswith("XOP") or u in ['DENT', 'ENT', 'EYE', 'REN', 'PT', 'GOP']) for u,l in db.execute(sa.select(beds.c.unit,beds.c.label).distinct().order_by(beds.c.label))]
    return dict(simulation_only=True,units=units,people=roster,orders=sorted(queue,key=lambda e:e["due"]),allergies=allergies)

from pydantic import Field
specialties={'GEN': ['General assessment', 'Reason for attendance;Baseline function;Previous treatment;Focused assessment;Care priorities'], 'MEDM': ['Male medical', 'Chronic illnesses;Cardiovascular history;Respiratory symptoms;Urinary symptoms;Medication adherence;Lifestyle history;Focused medical examination'], 'MEDF': ['Female medical', 'Chronic illness;Menstrual and reproductive history if relevant;Previous treatment;Medication adherence;Focused medical examination'], 'SUR': ['Surgical', 'Surgical condition;Previous operations;Anaesthesia history;Fasting status;Wounds;Drains;Postoperative complications'], 'LAB': ['Labour', 'Gravidity and parity;LMP;EDD;Gestational age;Antenatal attendance;Previous pregnancy outcomes;Previous caesareans;Current pregnancy;Contraction onset and frequency;Membrane rupture date and time;Liquor characteristics;Fetal movements;Vaginal bleeding;Abdominal examination;Obstetric findings;Maternal observations;Fetal observations by identity'], 'MAT': ['Maternity', 'Pregnancy history;Gestational age;Antenatal attendance;Pregnancy complications;Previous caesareans;Maternal findings;Fetal findings by identity'], 'PN': ['Postnatal', 'Delivery date and mode;Blood loss;Lochia;Breastfeeding;Uterine assessment;Perineal findings;Newborn status'], 'NBU': ['Newborn', 'Maternal history;Gestational age;Birth weight;Documented Apgar scores;Resuscitation;Feeding;Neonatal reflexes'], 'NICU': ['Neonatal ICU', 'Birth complications;Gestational age;Respiratory support;Oxygen requirements;Incubator care;Feeding tolerance;Infection history'], 'PAED': ['Paediatric', 'Caregiver history;Birth history;Immunisation;Developmental milestones;Nutrition;School history;Growth'], 'PICU': ['Paediatric ICU', 'Caregiver report;Critical illness;Ventilation;Neurological assessment;Fluid management;Invasive devices'], 'ICU': ['Intensive care', 'Critical illness timeline;Airway;Ventilation;Sedation;Neurological assessment;Haemodynamic monitoring;Organ support'], 'HDU': ['High dependency', 'Monitoring reason;Oxygen therapy;Cardiovascular stability;Fluid balance;Escalation history'], 'ED': ['Emergency', 'Triage findings;Mechanism of injury;Onset;SAMPLE history;ABCDE findings;Interventions and response'], 'ORTH': ['Orthopaedics', 'Injury mechanism;Fracture history;Limb movement;Neurovascular findings;Casts;Traction'], 'REN': ['Renal and dialysis', 'Kidney disease history;Dialysis schedule;Last dialysis;Vascular access;Recorded dry weight;Urine output;Fluid restrictions'], 'CARD': ['Cardiology', 'Chest pain history;Palpitations;Exercise tolerance;Cardiac procedures;ECG history;Cardiovascular risk factors'], 'PSY': ['Psychiatry', 'Mental status examination;Psychiatric history;Substance use;Behavioural observations;Documented safety concerns'], 'ONC': ['Oncology', 'Cancer history;Chemotherapy;Radiotherapy;Treatment complications;Pain;Nutrition;Functional status'], 'BURN': ['Burns', 'Cause and time;First aid;Affected areas;Documented extent;Inhalation exposure'], 'DENT': ['Dental', 'Dental complaint;Tooth location;Pain characteristics;Oral hygiene;Dental procedures;Oral examination'], 'ENT': ['Ear nose and throat', 'Hearing;Ear discharge;Nasal obstruction;Swallowing;Throat symptoms;Examination'], 'EYE': ['Ophthalmology', 'Visual changes;Eye pain;Discharge;Eye surgery;Corrective lenses;Visual acuity'], 'GYN': ['Gynaecology', 'Menstrual history;Pelvic symptoms;Vaginal bleeding;Obstetric history;Reproductive and surgical history'], 'OT': ['Theatre recovery', 'Procedure;Anaesthesia;Airway recovery;Consciousness;Pain;Wound and drains'], 'ISO': ['Isolation', 'Exposure history;Infectious symptoms;Isolation requirements;Infection prevention precautions'], 'PT': ['Physiotherapy', 'Functional limitations;Mobility;Muscle strength;Range of motion;Previous rehabilitation'], 'GOP': ['Outpatient', 'Reason for visit;Focused history;Previous treatment;Focused findings;Planned follow-up'], 'OPD': ['Day observation', 'Reason for observation;Recent events;Baseline status;Monitoring plan;Review and disposition']}
class Expansion(BaseModel):
    template:str="GEN"
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    unit:str=Field(pattern="^[A-Z][A-Z0-9]{1,9}$")
    label:str=Field(min_length=1,max_length=80)
    department:str=Field(min_length=1,max_length=80)
    expected:StrictInt=Field(ge=0,le=9999)
    amount:StrictInt=Field(ge=1,le=100)
    resource:str=Field(min_length=1,max_length=60)
    section:str=Field(min_length=1,max_length=80)
    term:Literal["Permanent","Temporary"]
    reason:str=Field(min_length=1,max_length=500)
    confirmed:StrictBool
    simulation_only:StrictBool

@router.post("/capacity",status_code=201)
def expand(payload:Expansion,request:Request,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    actor=actor_for(request,("Administrator",))
    values=payload.model_dump()
    u=payload.unit
    if payload.template not in specialties:raise HTTPException(422,"Unknown assessment template")
    if not key.int or not payload.confirmed or not payload.simulation_only or any(chr(0) in str(v) for v in values.values()):
        raise HTTPException(422,"Confirm resources and simulation mode")
    with db.begin():
        db.execute(sa.text("LOCK TABLE ward_beds IN SHARE ROW EXCLUSIVE MODE"))
        prior=db.execute(sa.select(capacity).where(capacity.c.id==key)).mappings().first()
        if prior:
            if prior["actor"]!=actor or prior["detail"]["request"]!=values:raise HTTPException(409,"Conflicting retry")
            response.status_code=200
            return prior["detail"]
        current=db.execute(sa.select(beds).where(beds.c.unit==u)).mappings().all()
        if len(current)!=payload.expected or any((b["label"],b["department"])!=(payload.label,payload.department) for b in current):
            raise HTTPException(409,"Capacity changed or code in use. Refresh beds.")
        if not current and db.scalar(sa.select(beds.c.code).where(sa.func.lower(beds.c.label)==payload.label.lower()).limit(1)):
            raise HTTPException(409,"Unit name already exists")
        last=max((int(b["code"].split("-")[1]) for b in current),default=0)
        if last+payload.amount>9999:raise HTTPException(422,"Location limit reached")
        codes=[f"{u}-{i:02}" for i in range(last+1,last+payload.amount+1)]
        db.execute(beds.insert(),[dict(unit=u,label=payload.label,department=payload.department,code=code) for code in codes])
        detail=dict(request=values,codes=codes)
        db.execute(capacity.insert().values(id=key,unit=u,actor=actor,detail=detail,simulation_only=True))
        return detail

@router.get("/capacity/{unit}")
def capacity_history(unit:str,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    adds=db.execute(sa.select(capacity).where(capacity.c.unit==unit)).mappings()
    events=[dict(at=x["created"],actor=x["actor"],codes=x["detail"]["codes"],**x["detail"]["request"]) for x in adds]
    for x in db.execute(sa.select(bed_events).join(beds).where(beds.c.unit==unit)).mappings():
        events.append(dict(at=x["changed"],actor=x["recorder"],codes=[x["code"]],reason=x["reason"],resource=x["state"]))
    return sorted(events,key=lambda row:row["at"],reverse=True)

from app.models.ward_admissions import notes

sections={
    "Consultation":["Presenting complaint","Duration","History of presenting illness","Medical history","Surgical history","Family and social history","Allergies and reactions","Current medicines and adherence","Immunisation and development","Obstetric and gynaecological history","Exposure and travel","Functional status","Review of systems","Physical examination","General appearance","Vital signs","Head and neck","Cardiovascular examination","Respiratory examination","Abdominal examination","Neurological examination","Musculoskeletal examination","Skin examination","Focused examination and consent","Investigations reviewed","Problem list","Follow-up and safety planning","Provisional diagnosis","Differential diagnosis","Confirmed diagnosis","Treatment plan"],
    "Progress note":["Progress","Examination","Assessment","Plan"],
    "Investigation request":["Type","Investigation","Indication","Additional notes"],
    "Discharge summary":["Final diagnosis","Hospital course","Treatment provided","Discharge medicines","Follow-up","Instructions"]
}

class ChartEntry(BaseModel):
    dispatch:StrictBool=False
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    version:StrictInt=Field(ge=0,le=2147483646)
    movement:StrictInt=Field(ge=0,le=2147483647)
    kind:str
    fields:dict[str,str]
    author:str=Field(min_length=1,max_length=100)
    amends:UUID|None=None
    reason:str|None=Field(default=None,min_length=1,max_length=500)
    simulation_only:StrictBool

def chart_location(db,pid):
    return (db.scalar(sa.select(sa.func.coalesce(sa.func.max(moves.c.seq),0)).where(moves.c.patient_id==pid)),
        db.scalar(sa.select(occupancy.c.bed).where(occupancy.c.patient_id==pid)))

@router.get("/records/{pid}")
def chart_get(pid:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    p=db.execute(sa.select(patients.c.is_active,patients.c.medical_record_number).where(patients.c.id==pid)).first()
    if not p:raise HTTPException(404,"Patient not found")
    movement,bed=chart_location(db,pid)
    rows=[dict(x) for x in db.execute(sa.select(notes).where(notes.c.patient_id==pid).order_by(notes.c.seq.desc())).mappings()]
    log=med_rows(db,[pid])
    taken={x["target"] for x in log if x["target"]}
    return dict(investigations=investigation_rows(db,pid),patient_id=pid,mrn=p.medical_record_number,active=p.is_active,flows=FLOW42,sections=sections,items=rows,
        version=rows[0]["seq"] if rows else 0,movement=movement,bed=bed,simulation_only=True,
        medication_version=max((x["seq"] for x in log),default=0),
        allergies=[x["agent"]+" · "+x["note"] for x in log if x["kind"]=="allergy" and x["id"] not in taken])

@router.post("/records/{pid}",status_code=201)
def chart_save(pid:UUID,x:ChartEntry,response:Response,request:Request,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    flow=x.kind in FLOW42
    actor=actor_for(request,roles42(x.kind,x.fields.get("Status")) if flow else ("Doctor",))
    allowed=FLOW42[x.kind][0]+["Status"] if flow else sections.get(x.kind,[])
    fields={k:v.strip() for k,v in x.fields.items() if v.strip()}
    if (not key.int or not x.simulation_only or not allowed or not fields
        or set(x.fields)-set(allowed) or any(len(v)>4000 for v in fields.values())
        or chr(0) in x.author+(x.reason or "")+"".join(fields.values())
        or bool(x.amends)!=bool(x.reason)):
        raise HTTPException(422,"Check documentation, simulation mode and amendment reason.")
    if x.kind=="Investigation request" and (fields.get("Type") not in ("Laboratory","Imaging") or not fields.get("Investigation") or not fields.get("Indication")):
        raise HTTPException(422,"Choose laboratory or imaging and enter investigation and indication.")
    if x.dispatch and (x.kind!="Investigation request" or x.amends):raise HTTPException(422,"Use a new investigation request.")
    data=dict(id=key,patient_id=pid,seq=x.version+1,signer=actor,fields=fields,**x.model_dump(exclude={"fields","version","dispatch"}))
    try:
        with db.begin():
            p=db.execute(sa.select(patients.c.is_active).where(patients.c.id==pid).with_for_update()).first()
            if not p:raise HTTPException(404,"Patient not found")
            old=db.execute(sa.select(notes).where(notes.c.id==key)).mappings().first()
            if old and bool(db.scalar(sa.select(investigations.c.id).where(investigations.c.request_id==key).limit(1)))!=x.dispatch:
                raise HTTPException(409,"Request type changed.")
            if x.amends and db.scalar(sa.select(investigations.c.id).where(investigations.c.request_id==x.amends).limit(1)):
                raise HTTPException(409,"Dispatched orders are permanent. Cancel pending orders before reordering.")
            if old:
                if any(old[k]!=v for k,v in data.items()):raise HTTPException(409,"Conflicting retry")
                response.status_code=200
            else:
                if not p.is_active:raise HTTPException(409,"Inactive patient")
                mv,bed=chart_location(db,pid)
                if mv!=x.movement:raise HTTPException(409,"Location changed. Reload the record.")
                if flow:guard42(db,pid,x,fields,bed)
                db.execute(notes.insert().values(**data,bed=bed))
                if x.dispatch:
                    db.execute(investigations.insert().values(id=uuid4(),request_id=key,seq=1,action="Ordered",author=x.author,signer=actor,detail=fields["Indication"],simulation_only=True))
    except sa.exc.IntegrityError as err:
        raise HTTPException(409,"Record changed or amendment unavailable. Reload and review.") from err
    return dict(id=key,patient_id=pid,simulation_only=True)

from app.models.ward_admissions import assessments
from datetime import datetime as Clock28, timezone as UTC28, timedelta as Delta28
def unit_template(db,u):
    if u in specialties:return u
    for detail in db.scalars(sa.select(capacity.c.detail).where(capacity.c.unit==u)):
        if detail["request"]["expected"]==0:return detail["request"].get("template","GEN")
    return "GEN"

def forms28(code):
    title,extra=specialties[code]
    focus={title+" · unit assessment":extra}
    history={
      "Admission and source":"Mode of arrival;Referral facility;Accompanying person;Source and reliability;Language and interpreter;Next of kin;Belongings;Orientation;Registration history reviewed",
      "Presenting illness":"Complaints;Patient’s description;Onset;Location;Duration;Character;Aggravating factors;Relieving factors;Associated symptoms;Severity;Progression;Prior treatment and response",
      "Medical and surgical history":"Previous illness and chronic conditions;Prior admissions and injuries;Infections;Blood transfusions;Operations and dates;Surgical and anaesthetic complications",
      "Medication and allergy history":"Medicines;Previous medications;Adherence;Herbal and OTC medicines;Adverse reactions;Allergy status;Allergies",
      "Family and social":"Family conditions and similar illness;Occupation and marital status;Living arrangements;Smoking and alcohol;Substance use;Social support;Financial concerns;Culture and religion",
      "Daily living":"Appetite and diet;Weight changes;Feeding and swallowing;Fluid intake;Urinary patterns;Bowel habits and last movement;Incontinence;Sleep and rest;Sleeping medication;Mobility and falls;Hygiene and feeding independence;Devices and dependency",
      "Additional history if relevant":"Obstetric and menstrual history;Previous deliveries and complications;Contraception;Antenatal and birth history;Development and caregiver;Feeding history;Immunisation and tetanus;Mental health and treatment;Emotional status and coping"
    }
    systems="General;Neurological;Cardiovascular;Respiratory;Gastrointestinal;Genitourinary;Musculoskeletal;Skin;Endocrine;Reproductive;Psychological"
    exam={"Review of systems":";".join("Symptoms · "+s for s in systems.split(";")),
          "Head-to-toe examination":";".join("Exam · "+s for s in (systems+";Head and neck;Eyes;Nutrition").split(";")),
          "Vital signs and pain":"Blood pressure;Pulse;Respiratory rate;Temperature;Oxygen saturation;Glucose and unit;Weight and height;Pain score, scale, site and character",
          "Risk assessment":"Falls;Pressure injury;Nutrition;Aspiration;Dependency;Infection precautions"}
    return {
      **{name:{name:"Observed EAT;"+line+(";Include in balance" if name in VOLUME29 else "")+";Notes"} for name,line in CHARTS29.items()},
      "Admission":{**focus,**history,**exam},
      "Transfer":{**focus,"Receiving assessment":"Condition on arrival;Prior findings reviewed;Outstanding tasks reviewed;Care to continue;Changes",**exam},
      "Shift reassessment":{**focus,"Shift review":"Changes since handover;Care provided;Patient response;Outstanding care",**exam},
      "Care plan":{"Nursing process":"Subjective findings;Objective findings;Nursing diagnosis;Plan status;Priority;Goals;Outcome measures;Interventions;Rationale;Responsible staff;Implementation;Patient involvement;Evaluation;Next review"},
      "Kardex":{"Care requirements":"Attending doctor;Diet and feeding;Mobility;Elimination;Hygiene;IV fluids, volume, rate and times;Procedures and status;Investigation updates;Nursing interventions;Monitoring frequency;Precautions;Wound care and next dressing;Devices and drains;Education;Special instructions;Outstanding activities;Discharge planning"},
      "Intervention":{"Intervention":"Activity;Completion time;Response;Follow-up"},
      "Progress":{"Nursing progress":"Condition;Care provided;Response;Next steps"},
      "SBAR":{"Shift handover":"Situation;Background;Assessment;Recommendation"},
      "Discharge":{"Discharge assessment":"Condition at discharge;Self-care;Medication review;Education and understanding;Follow-up;Transport and support;Belongings returned;Outstanding concerns"}}

import re as re29
CHARTS29={
 "Pain observation":"Pain score;Site;Character;Notes on response",
 "Fluid intake":"Source;Volume (mL);Route",
 "Fluid output":"Source;Volume (mL);Characteristics",
 "Wound and dressing":"Wound site;Appearance;Dimensions and unit;Drainage;Dressing applied;Review plan",
 "Turning and positioning":"Position;Assistance;Skin observations;Tolerance;Next review",
 "Neurological observations":"Consciousness;Pupils;Motor response;Speech;Recorded score and scale;Changes",
 "Blood glucose":"Glucose;Glucose unit;Sample and context;Action documented",
 "Oxygen therapy":"Device;Flow (L/min);Oxygen concentration (%);SpO2 (%);Response",
 "IV cannula":"Cannula site;Device and gauge;Insertion details;Site assessment;Patency;Action",
 "Drain monitoring":"Drain site;Drain identifier;Appearance;Volume drained (mL);Patency;Action",
 "Blood transfusion":"Product;Unit reference;Stage;Volume transfused (mL);Checks;Observations;Reaction and actions",
 "Feeding and nutrition":"Feed or meal;Route;Amount with unit;Volume taken (mL);Tolerance;Support provided;Diet and texture;Nutrition goals;Feeding assistance;Intake assessment;Follow-up"
}
VOLUME29={"Fluid intake":("in","Volume (mL)"),"Fluid output":("out","Volume (mL)"),
 "Feeding and nutrition":("in","Volume taken (mL)"),"Blood transfusion":("in","Volume transfused (mL)"),
 "Drain monitoring":("out","Volume drained (mL)")}
def shift29(t):
    local=t.astimezone(UTC28(Delta28(hours=3)))
    h=local.hour
    return (local.date()-Delta28(days=int(h<7)), "Morning" if 7<=h<15 else "Afternoon" if 15<=h<23 else "Night")

def validate29(db,pid,x):
    def reject(message):raise HTTPException(422,message)
    f=x.fields
    raw=f.get("Observed EAT","")
    if not re29.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2})?",raw):reject("Enter the observation time in Nairobi time.")
    try:t=Clock28.fromisoformat(raw+"+03:00")
    except ValueError:reject("Invalid observation time.")
    if shift29(t)!=(x.day,x.shift):reject("Observation falls outside the selected shift. Check the shift date.")
    start=db.scalar(sa.select(moves.c.at_time).where(moves.c.patient_id==pid,moves.c.seq==x.movement))
    if not start or t<start.replace(microsecond=0) or t>db.scalar(sa.select(sa.func.clock_timestamp())):reject("Use a time during the current location and no later than now.")
    for k in ("Volume (mL)","Volume taken (mL)","Volume transfused (mL)","Volume drained (mL)","Glucose","Flow (L/min)","Oxygen concentration (%)","SpO2 (%)"):
        if k in f and (not re29.fullmatch(r"[0-9]{1,7}(?:[.][0-9]{1,2})?",f[k]) or ("%" in k and float(f[k])>100)):
            reject("Check "+k+" and use up to two decimal places.")
    if x.kind=="Pain observation" and "Pain score" in f and not re29.fullmatch(r"(?:[0-9]|10)",f["Pain score"]):reject("Use a whole number from 0 to 10.")
    if f.get("Glucose unit") not in (None,"mg/dL","mmol/L"):reject("Select the glucose unit.")
    if x.signed:
        needed=CHARTS29[x.kind].split(";")[:1]
        if x.kind.startswith("Fluid "):needed+=["Volume (mL)"]
        if x.kind=="Blood glucose":needed+=["Glucose unit"]
        if x.kind=="Blood transfusion":needed+=["Unit reference","Stage"]
        if any(not f.get(k) for k in needed):reject("Required to sign: "+", ".join(needed))
    if x.kind in VOLUME29:
        _,key=VOLUME29[x.kind]
        if f.get("Include in balance") not in ("Yes","No"):reject("Specify whether to include this volume in the balance.")
        if f["Include in balance"]=="Yes" and key not in f:reject("Enter a volume before including it in the balance.")

class Assessment28(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    version:StrictInt=Field(ge=0,lt=2147483647)
    movement:StrictInt=Field(gt=0,lt=2147483647)
    template:str
    kind:str
    fields:dict[str,str]
    author:str=Field(min_length=1,max_length=100)
    amends:UUID|None=None
    reason:str|None=Field(default=None,min_length=1,max_length=500)
    simulation_only:StrictBool
    signed:StrictBool
    day:date
    shift:Literal["Morning","Afternoon","Night"]

@router.post("/assessments/{pid}",status_code=201)
def save28(pid:UUID,x:Assessment28,response:Response,request:Request,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    actor=actor_for(request,("Nurse",))
    if not key.int or not x.simulation_only or chr(0) in x.author+(x.reason or "") or bool(x.amends)!=bool(x.reason):
        raise HTTPException(422,"Check simulation, name and revision reason")
    data=x.model_dump(exclude={"version"})
    data.update(patient_id=pid,seq=x.version+1,id=key,signer=actor)
    try:
        with db.begin():
            if not db.scalar(sa.select(patients.c.is_active).where(patients.c.id==pid).with_for_update()):raise HTTPException(409,"Patient unavailable")
            old=db.execute(sa.select(assessments).where(assessments.c.id==key)).mappings().first()
            if old:
                if any(old[k]!=v for k,v in data.items()):raise HTTPException(409,"Retry changed")
                response.status_code=200
            else:
                mv,bed=chart_location(db,pid)
                if not bed or mv!=x.movement or unit_template(db,bed.split("-")[0])!=x.template:
                    raise HTTPException(409,"Location changed. Reload the nursing station.")
                dob=db.scalar(sa.select(patients.c.date_of_birth).where(patients.c.id==pid))
                _,extra=form37(x.template,dob,db.scalar(sa.select(sa.func.now())))
                form={**forms28(x.template),**extra}.get(x.kind,{})
                if x.kind in extra:check37(db,pid,x)
                valid={s for line in form.values() for s in line.split(";")}
                if not form or not any(x.fields.values()) or set(x.fields)-valid or any(len(v)>6000 or chr(0) in v for v in x.fields.values()):
                    raise HTTPException(422,"Enter findings for the selected form.")
                if x.kind=="Care plan":
                    if x.fields.get("Plan status") not in (None,"Active","Review due","Completed","Discontinued") or x.fields.get("Priority") not in (None,"High","Medium","Low"):
                        raise HTTPException(422,"Check care plan priority and status.")
                    if x.signed and not all(x.fields.get(k) for k in ("Nursing diagnosis","Goals","Interventions")):
                        raise HTTPException(422,"Signing requires nursing diagnosis, goals and interventions.")
                if x.kind in CHARTS29:validate29(db,pid,x)
                if x.kind=="Blood transfusion":nurse46(db,pid,x)
                if x.amends:
                    prev=db.execute(sa.select(assessments).where(assessments.c.id==x.amends)).mappings().first()
                    if not prev or prev["movement"]!=mv or (prev["signed"] and not x.signed):
                        raise HTTPException(409,"Review the previous entry")
                db.execute(assessments.insert().values(**data,bed=bed))
    except sa.exc.IntegrityError as exc:raise HTTPException(409,"Chart changed. Refresh and review.") from exc
    return dict(id=key,patient_id=pid,simulation_only=True)

@router.get("/assessments/{pid}")
def get28(pid:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    p=db.execute(sa.select(patients).where(patients.c.id==pid)).mappings().first()
    if not p:raise HTTPException(404,"Unknown patient")
    mv,bed=chart_location(db,pid)
    code=unit_template(db,bed.split("-")[0]) if bed else "GEN"
    stay=db.execute(sa.select(moves).where(moves.c.patient_id==pid,moves.c.action=="admit").order_by(moves.c.seq.desc())).mappings().first()
    start=stay["seq"] if stay and bed else mv+1
    def rows(t):return [dict(r) for r in db.execute(sa.select(t).where(t.c.patient_id==pid).order_by(t.c.seq.desc())).mappings()]
    entries=rows(assessments)
    docs=rows(notes)
    log=med_rows(db,[pid])
    targets={r["target"] for r in log}
    chart=[r for r in log if r["id"] not in targets and (r["kind"]=="allergy" or (r["kind"]=="order" and r["movement"]>=start))]
    vitals=[]
    if db.scalar(sa.text("SELECT count(*)=2 FROM information_schema.columns WHERE table_schema='public' AND table_name='clinical_observations' AND column_name IN ('patient_id','recorded_at')")):
        for row in db.execute(sa.text("SELECT to_jsonb(o) FROM clinical_observations o WHERE patient_id=:pid ORDER BY recorded_at DESC LIMIT 3"),dict(pid=pid)).scalars():
            vitals.append({k:v for k,v in row.items() if k in ("heart_rate","pulse","temperature","temperature_c","respiratory_rate","oxygen_saturation","systolic_bp","diastolic_bp","spo2","recorded_at") and v is not None})
    maternity=[]
    if code in ("LAB","MAT","PN") and db.scalar(sa.text("SELECT to_regclass('public.maternity_panels') IS NOT NULL AND to_regclass('public.maternity_readings') IS NOT NULL")):
        q=sa.text("""WITH recent AS (
        SELECT DISTINCT ON (pregnancy_id,fetus_id,subject_type) id,pregnancy_id,fetus_id,subject_type,observed_at
        FROM maternity_panels WHERE patient_id=:pid
        ORDER BY pregnancy_id,fetus_id,subject_type,observed_at DESC,id DESC)
        SELECT p.pregnancy_id,p.fetus_id,p.subject_type,p.observed_at,to_jsonb(r)
        FROM recent p JOIN maternity_readings r ON r.panel_id=p.id ORDER BY p.observed_at DESC""")
        for pregnancy,fetus,subject,at,v in db.execute(q,dict(pid=pid)):
            value=v.get("number_value")
            if value is None:value=v.get("text_value")
            maternity.append(dict(episode=str(pregnancy),subject=subject,identity=str(fetus or "Mother"),time=at.isoformat(),measurement=v.get("label") or v.get("code") or v.get("measurement_code") or "Recorded measurement",value=str(value if value is not None else "See maternity chart"),unit=v.get("unit") or ""))
    now37=db.scalar(sa.select(sa.func.now()))
    name37,extra37=form37(code,p.get("date_of_birth"),now37)
    return dict(specialty=context37(db,pid,p.get("date_of_birth"),name37,now37),investigations=investigation_rows(db,pid),charts=list(CHARTS29)+list(extra37),volumes=VOLUME29,maternity=maternity,simulation_only=True,patient_id=pid,name=p["first_name"]+" "+p["last_name"],mrn=p["medical_record_number"],dob=p.get("date_of_birth"),sex=p.get("sex"),
        registered=p.get("medical_history"),allergies=p.get("allergies"),movement=mv,bed=bed,admission=start,admitted=stay["at_time"] if stay and bed else None,
        template=code,label=specialties[code][0],forms={**forms28(code),**extra37},entries=entries,version=entries[0]["seq"] if entries else 0,
        doctors=docs,meds=chart,vitals=vitals,events=[r for r in rows(nursing) if r["movement"]>=start])

from app.models.ward_admissions import investigations

from app.models.ward_admissions import receipts33
from sqlalchemy.dialects.postgresql import insert as insert33

@router.post("/result-receipts/{pid}/{eid}/{role}")
def acknowledge33(pid:UUID,eid:UUID,role:Literal["Doctor","Nurse"],request:Request,db:Session=Depends(get_db)):
    signer=actor_for(request,(role,))
    with db.begin():
        hit=db.scalar(sa.select(investigations.c.id).select_from(investigations.join(notes)).where(
            investigations.c.id==eid,notes.c.patient_id==pid,notes.c.simulation_only.is_(True),
            investigations.c.simulation_only.is_(True),investigations.c.action=="Verified"))
        if not hit:raise HTTPException(404,"Verified event unavailable for this patient")
        db.execute(insert33(receipts33).values(event_id=eid,role=role,signer=signer).on_conflict_do_nothing())
        row=db.execute(sa.select(receipts33).where(receipts33.c.event_id==eid,receipts33.c.role==role)).mappings().one()
        return dict(row,simulation_only=True)

def receipts_for33(db,ids):
    out={}
    if ids:
        for r in db.execute(sa.select(receipts33).where(receipts33.c.event_id.in_(ids))).mappings():
            out.setdefault(r["event_id"],{})[r["role"]]=dict(r)
    return out

# Synthetic training configuration. Inclusive whole years at order date.
# test, parameter, unit, sex (* accepts any), first age, last age,
# reference low, reference high, critical low, critical high
RULES33=[
    ("Training panel","Demo index","demo","*",0,17,"2","8","0","10"),
    ("Training panel","Demo index","demo","*",18,130,"3","9","1","11"),
]
FBC33=dict(zip("haemoglobin|haematocrit|red blood cells|white blood cells|platelets|mcv|mch|mchc|rdw|neutrophils|lymphocytes|monocytes|eosinophils|basophils".split("|"),
    ["g/dL","%","10^12/L","10^9/L","10^9/L","fL","pg","g/dL"]+["%"]*6))

def templates33(test,dob,sex,created):
    from datetime import timedelta,timezone
    day=created.astimezone(timezone(timedelta(hours=3))).date()
    if not dob or dob>day:return {}
    age=day.year-dob.year-((day.month,day.day)<(dob.month,dob.day))
    rules={}
    for t,n,u,s,a,b,l,h,lo,hi in RULES33:
        if t.casefold()!=test.strip().casefold() or not a<=age<=b or (s!="*" and s.casefold()!=str(sex).casefold()):continue
        if n in rules or not Decimal(lo)<Decimal(l)<=Decimal(h)<Decimal(hi):raise HTTPException(422,"Conflicting training templates")
        rules[n]=dict(unit=u,low=l,high=h,bottom=lo,top=hi)
    return rules

def evaluate33(test,params,rules):
    for p in params:
        name=" ".join(p["name"].casefold().split())
        rule=rules.get(p["name"])
        unit=FBC33.get(name) if " ".join(test.casefold().split()) in ("full blood count","fbc") else None
        if (unit and p["unit"]!=unit) or (rule and rule["unit"]!=p["unit"]):
            raise HTTPException(422,"Check training unit for "+p["name"])
        if unit or rule:
            if not re.fullmatch(r"-?[0-9]{1,12}(?:[.][0-9]{1,8})?",p["value"]):raise HTTPException(422,"Numeric result required")
        if rule:
            if (p["low"],p["high"])!=(rule["low"],rule["high"]):raise HTTPException(409,"Template changed. Refresh and check limits.")
            v=Decimal(p["value"])
            p.update(template=rule,critical=v<=Decimal(rule["bottom"]) or v>=Decimal(rule["top"]))

def investigation_rows(db,pid=None,department=None):
    q=sa.select(notes.c.id,notes.c.patient_id,notes.c.fields,notes.c.author,notes.c.bed,notes.c.movement,patients.c.sex,patients.c.date_of_birth,
        patients.c.first_name,patients.c.last_name,patients.c.medical_record_number,occupancy.c.bed.label("current_bed")
    ).select_from(notes.join(patients,notes.c.patient_id==patients.c.id).outerjoin(occupancy,occupancy.c.patient_id==patients.c.id)).where(
        notes.c.id.in_(sa.select(investigations.c.request_id)),notes.c.simulation_only.is_(True)).order_by(notes.c.created.desc())
    if pid is not None:q=q.where(notes.c.patient_id==pid)
    rows={r["id"]:dict(r,events=[]) for r in db.execute(q).mappings() if not department or r["fields"]["Type"]==department}
    if rows:
        for e in db.execute(sa.select(investigations).where(investigations.c.request_id.in_(rows)).order_by(investigations.c.seq)).mappings():
            order=rows[e["request_id"]]
            order["events"].append(dict(e))
            order["state"]=e["action"]
            order["version"]=e["seq"]
    for order in rows.values():
        for event in order["events"]:
            if event["action"]=="Report" and not department and (order["state"]!="Verified" or event["seq"]!=order["version"]-1):
                event["detail"]="Unreleased"
    attach31(db,rows,department)
    seen=receipts_for33(db,[e["id"] for o in rows.values() for e in o["events"] if e["action"]=="Verified"])
    for o in rows.values():
        dob,sex=o.pop("date_of_birth"),o.pop("sex")
        o["receipts"]=seen.get(o["events"][-1]["id"],{})
        if department=="Laboratory":
            o["rules"]=templates33(o["fields"]["Investigation"],dob,sex,o["events"][0]["created"])
    return list(rows.values())

@router.get("/investigations")
def queue30(response:Response,department:Literal["Laboratory","Imaging"],db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    return dict(simulation_only=True,items=investigation_rows(db,department=department))

from app.models.ward_admissions import report_data
from decimal import Decimal
import io,base64,re
from PIL import Image

class Parameter31(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    name:str=Field(min_length=1,max_length=80)
    value:str=Field(min_length=1,max_length=120)
    unit:str=Field(min_length=1,max_length=32)
    low:str=Field(default="",max_length=24)
    high:str=Field(default="",max_length=24)

class Report31(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    parameters:list[Parameter31]=Field(default_factory=list,max_length=40)
    technique:str=Field(default="",max_length=800)
    findings:str=Field(default="",max_length=4000)
    impression:str=Field(default="",max_length=2000)
    image:str=Field(default="",max_length=2800000)

def package31(payload,lab):
    if not payload:return None
    def invalid(message):raise HTTPException(422,message)
    detail=payload.model_dump(exclude={"image"})
    if any(chr(0) in v for v in (payload.technique,payload.findings,payload.impression)):
        invalid("Invalid report text")
    image=None
    if lab:
        if payload.image or payload.findings or payload.technique or payload.impression or not payload.parameters:
            invalid("Enter laboratory results only")
        seen=set()
        for r in payload.parameters:
            name=" ".join(r.name.casefold().split())
            if name in seen or any(any(ord(ch)<32 for ch in s) for s in r.model_dump().values()):
                invalid("Duplicate parameter or invalid characters")
            seen.add(name)
            if r.low or r.high:
                if not all(re.fullmatch(r"-?[0-9]{1,12}(?:[.][0-9]{1,8})?",s) for s in (r.low,r.high,r.value)):
                    invalid("Use a numeric result and both interval limits or leave both limits empty")
                if Decimal(r.low)>Decimal(r.high):invalid("Lower limit exceeds upper limit")
    else:
        if payload.parameters or not payload.findings or not payload.impression:invalid("Enter findings and impression")
        if payload.image:
            try:
                data=base64.b64decode(payload.image,validate=True)
                if len(data)>2097152:invalid("Image exceeds 2 MiB")
                with Image.open(io.BytesIO(data),formats=["PNG","JPEG"]) as img:
                    if img.width*img.height>4000000 or getattr(img,"n_frames",1)!=1:invalid("Single image up to 4 megapixels required")
                    img.load()
                    from PIL.ImageOps import exif_transpose
                    clean=exif_transpose(img).convert("RGB")
                    clean.info.clear()
                    out=io.BytesIO()
                    clean.save(out,format="PNG")
                    image=out.getvalue()
            except (ValueError,SyntaxError,OSError,Image.DecompressionBombError,OverflowError):
                invalid("Invalid JPEG or PNG")
    return dict(payload=detail,image=image,simulation_only=True)

def attach31(db,rows,department):
    visible={}
    for order in rows.values():
        for event in order["events"]:
            if event["action"]=="Report" and (department or (order["state"]=="Verified" and event["seq"]==order["version"]-1)):
                visible[event["id"]]=event
    if visible:
        for event_id,values,picture in db.execute(sa.select(report_data.c.event_id,report_data.c.payload,report_data.c.image.is_not(None)).where(report_data.c.event_id.in_(visible))):
            visible[event_id].update(structured=values,attachment=picture)

@router.get("/diagnostic-image/{patient_id}/{event_id}")
def image31(patient_id:UUID,event_id:UUID,db:Session=Depends(get_db)):
    q=sa.select(report_data.c.image).select_from(report_data.join(investigations).join(notes,notes.c.id==investigations.c.request_id)).where(
        notes.c.patient_id==patient_id,report_data.c.event_id==event_id,investigations.c.action=="Report")
    picture=db.scalar(q)
    if not picture:raise HTTPException(404,"Image unavailable")
    return Response(content=picture,media_type="image/png",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@router.get("/verified-updates/{pid}")
def notifications31(pid:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    items=[dict(r) for r in db.execute(sa.select(
        investigations.c.id,investigations.c.created,notes.c.fields["Investigation"].as_string().label("test")
    ).select_from(investigations.join(notes)).where(notes.c.patient_id==pid,investigations.c.action=="Verified").order_by(investigations.c.created.desc())).mappings()]
    seen=receipts_for33(db,[r["id"] for r in items])
    if items:
        reports=investigations.alias()
        flags={eid:any(p.get("critical") for p in data.get("parameters",[])) for eid,data in db.execute(
            sa.select(investigations.c.id,report_data.c.payload).select_from(investigations.join(reports,
            sa.and_(reports.c.request_id==investigations.c.request_id,reports.c.seq==investigations.c.seq-1))
            .join(report_data,report_data.c.event_id==reports.c.id)).where(investigations.c.id.in_([i["id"] for i in items])))}
        for i in items:i["critical"]=flags.get(i["id"],False)
    return dict(patient_id=pid,simulation_only=True,items=[dict(r,receipts=seen.get(r["id"],{})) for r in items])

class Step30(BaseModel):
    structured:Report31|None=None
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    patient_id:UUID
    version:StrictInt=Field(ge=1,lt=2147483647)
    action:Literal["Collected","Received","Performed","Report","Returned","Verified","Cancelled"]
    author:str=Field(min_length=1,max_length=100)
    detail:str=Field(min_length=1,max_length=6000)
    specimen:str|None=Field(default=None,min_length=1,max_length=64,pattern="^[A-Z0-9-]+$")
    simulation_only:StrictBool

@router.post("/investigations/{oid}",status_code=201)
def step30(oid:UUID,x:Step30,response:Response,request:Request,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    if not x.simulation_only or not key.int or chr(0) in x.author+x.detail or (x.action=="Collected")!=bool(x.specimen):
        raise HTTPException(422,"Check simulation fields and specimen reference.")
    try:
        with db.begin():
            parent=db.execute(sa.select(notes).where(notes.c.id==oid,notes.c.patient_id==x.patient_id,notes.c.kind=="Investigation request").with_for_update()).mappings().first()
            if not parent:raise HTTPException(404,"Request not found for this patient.")
            lab=parent["fields"]["Type"]=="Laboratory"
            role="Laboratory" if lab else "Radiology"
            roles=("Doctor",) if x.action=="Cancelled" else (role+"Verifier",) if x.action in ("Verified","Returned") else ("Nurse","Laboratory") if x.action=="Collected" else (role,)
            signer=actor_for(request,roles)
            if x.structured and x.action!="Report":raise HTTPException(422,"Only reports accept measurements and images")
            package=package31(x.structured,lab)
            data=dict(id=key,request_id=oid,seq=x.version+1,signer=signer,**x.model_dump(exclude={"version","patient_id","structured"}))
            prior=db.execute(sa.select(investigations).where(investigations.c.id==key)).mappings().first()
            if prior:
                previous=db.execute(sa.select(report_data.c.payload,report_data.c.image,report_data.c.simulation_only).where(report_data.c.event_id==key)).mappings().first()
                if previous:
                    for p in previous["payload"].get("parameters",[]):
                        p.pop("critical",None)
                        p.pop("template",None)
                if (dict(previous) if previous else None)!=package or any(prior[k]!=v for k,v in data.items()):raise HTTPException(409,"Retry changed")
                response.status_code=200
            else:
                last=db.execute(sa.select(investigations).where(investigations.c.request_id==oid).order_by(investigations.c.seq.desc()).limit(1)).mappings().first()
                allowed={"Ordered":("Collected" if lab else "Performed","Cancelled"),"Collected":("Received",),"Received":("Report",),"Performed":("Report",),"Report":("Verified","Returned"),"Returned":("Report",)}
                if not last or last["seq"]!=x.version or x.action not in allowed.get(last["action"],()):
                    raise HTTPException(409,"Step unavailable. Refresh the queue.")
                if x.action=="Verified" and x.author.casefold()==last["author"].casefold():
                    raise HTTPException(409,"A different reviewer must verify this result.")
                if package and lab:
                    dob,sex=db.execute(sa.select(patients.c.date_of_birth,patients.c.sex).where(patients.c.id==x.patient_id)).one()
                    test=parent["fields"]["Investigation"]
                    created=db.scalar(sa.select(investigations.c.created).where(investigations.c.request_id==oid,investigations.c.seq==1))
                    evaluate33(test,package["payload"]["parameters"],templates33(test,dob,sex,created))
                db.execute(investigations.insert().values(**data))
                if package:db.execute(report_data.insert().values(event_id=key,**package))
    except sa.exc.IntegrityError as exc:
        raise HTTPException(409,"Duplicate specimen reference or stale request. Refresh to review.") from exc
    return dict(id=key,simulation_only=True)

@router.get("/monitor/{pid}")
def monitor36(pid:UUID,response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    db.execute(sa.text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    if not db.scalar(sa.select(patients.c.id).where(patients.c.id==pid)):
        raise HTTPException(404,"Unknown patient")
    now=db.scalar(sa.select(sa.func.now()))
    rows=[]
    timeline=[]
    def event(at,group,title):
        timeline.append(dict(at=at,group=group,title=title))
    def add(at,key,value,unit="",second=None):
        if value is not None and value!="":
            rows.append(dict(at=at,key=key,value=value,unit=unit,second=second))
    def records(t):
        return [dict(r) for r in db.execute(sa.select(t).where(t.c.patient_id==pid).order_by(t.c.seq.desc())).mappings()]
    raw=db.execute(sa.text("""SELECT to_jsonb(o),recorded_at FROM clinical_observations o
        WHERE patient_id=:pid AND recorded_at<=now() AND recorded_at>=now()-interval '168 hours'
        ORDER BY recorded_at DESC LIMIT 5001"""),dict(pid=pid)).all()
    for r,at in raw[:5000]:
        add(at,"bp",r.get("systolic_bp"),"mmHg",r.get("diastolic_bp"))
        add(at,"hr",r.get("heart_rate",r.get("pulse")),"bpm")
        add(at,"rr",r.get("respiratory_rate"),"/min")
        add(at,"temp",r.get("temperature_c",r.get("temperature")),"°C")
        add(at,"spo",r.get("oxygen_saturation",r.get("spo2")),"%")
        add(at,"loc",r.get("consciousness"))
        event(at,"Observations","Vital signs recorded")
    movement,bed=chart_location(db,pid)
    visits=records(moves)
    start=next((m["seq"] for m in visits if m["action"]=="admit"),movement+1) if bed else movement+1
    for m in visits:
        event(m["at_time"],"Movement",m["action"]+" · "+(m["origin"] or "Outside")+" → "+(m["destination"] or "Outside"))
    summary={}
    def current(t):
        items=records(t)
        old={n["amends"] for n in items}
        return [n for n in items if n["id"] not in old]
    for n in current(notes):
        event(n["created"],"Doctor",n["kind"]+" · "+n["author"])
        if n["movement"]>=start:
            for k in ("Presenting complaint","Provisional diagnosis","Confirmed diagnosis","Assessment","Plan"):
                if n["fields"].get(k):summary.setdefault(k,n["fields"][k])
    for n in current(assessments):
        if not n["signed"]:continue
        f=n["fields"]
        event(n["created"],"Nursing",n["kind"]+" · "+n["author"])
        if n["movement"]>=start:
            for k in ("Care priorities","Nursing interventions","Outstanding concerns","Reason for admission","Current problems","Complaints","Nursing diagnosis","Interventions","Goals","Outstanding care"):
                if f.get(k):summary.setdefault(k,f[k])
        if not f.get("Observed EAT"):continue
        at=Clock28.fromisoformat(f["Observed EAT"]+"+03:00")
        if not now-Delta28(hours=168)<=at<=now:continue
        if n["kind"]=="Blood glucose":add(at,"glucose",f.get("Glucose"),f.get("Glucose unit"))
        if n["kind"]=="Pain observation":add(at,"pain",f.get("Pain score"),"/10")
        if n["kind"]=="Neurological observations":add(at,"loc",f.get("Consciousness"))
        if n["kind"]=="Oxygen therapy":add(at,"spo",f.get("SpO2 (%)"),"%")
    tasks=records(nursing)
    closed={n["target"] for n in tasks if n["target"]}
    todo=[dict(text=n["body"],due=n["due"]) for n in tasks if n["movement"]>=start and n["due"] and n["id"] not in closed]
    for n in tasks:event(n["created"],"Nursing",n["kind"]+" · "+n["author"])
    meds=med_rows(db,[pid])
    agents={n["id"]:n["agent"] for n in meds}
    for n in meds:
        event(n["created"],"Medication",n["kind"]+" · "+(n["agent"] or agents.get(n["target"]) or "Medication")+" · "+n["author"])
    rx=rx_data(db,pid)
    for n in rx["events"]:event(n["created"],"Prescription",n["action"]+" · "+n["actor"])
    pending=[]
    for o in investigation_rows(db,pid):
        test=o["fields"]["Investigation"]
        for e in o["events"]:event(e["created"],"Investigation",test+" · "+e["action"])
        if o["state"] not in ("Verified","Cancelled"):pending.append(test+" · "+o["state"])
    return dict(patient_id=pid,simulation_only=True,asof=now,movement=movement,bed=bed,
        points=rows,truncated=len(raw)>5000,summary=summary,tasks=todo,pending=pending,
        meds=[n["agent"]+" · "+n["route"]+" · "+n["state"] for n in rx["courses"] if n["state"] in ("active","held")],
        events=sorted(timeline,key=lambda x:x["at"],reverse=True))

# Documentation templates for synthetic patients. No clinical thresholds.
SPEC37={
 "Newborn":("Birth weight (g);Current weight (g);Length (cm);Head circumference (cm);Feeding;Temperature (C);Jaundice observations;Respiratory observations"),
 "Paediatric":("Weight (kg);Height (cm);Head circumference (cm);Feeding;Development;Activity;Caregiver observations"),
 "Labour":("Contractions;Membrane status;Labour progress;Maternal observations;Partograph review"),
 "Postnatal":("Lochia;Uterine tone;Vaginal bleeding;Recovery;Feeding support"),
 "Critical care":("Ventilation;Oxygen support;Neurological observations;Fluid balance review;Lines and devices"),
 "Surgical":("Procedure;Wound assessment;Drains;Postoperative observations"),
 "Recovery":("Anaesthesia;Airway;Consciousness;Pain observations;Recovery progress"),
 "Emergency":("Triage category;Presentation;Assessment;Reassessment;Disposition"),
 "Dental":("Dental history;Tooth or site;Findings;Procedure;Follow-up"),
 "Medical":("Current concerns;Glucose review;Pain observations;Fluid balance review;Care priorities")
}
def select37(code,dob,day):
    unit={"LAB":"Labour","MAT":"Labour","PN":"Postnatal","NBU":"Newborn","NICU":"Newborn","PAED":"Paediatric","PICU":"Paediatric",
          "ICU":"Critical care","HDU":"Critical care","SUR":"Surgical","ORTH":"Surgical","BURN":"Surgical","OT":"Recovery","ED":"Emergency","DENT":"Dental"}
    if code in unit:return unit[code]
    if dob and day>=dob:
        if (day-dob).days<28:return "Newborn"
        if day.year-dob.year-((day.month,day.day)<(dob.month,dob.day))<18:return "Paediatric"
    return "Medical"

def form37(code,dob,now):
    name=select37(code,dob,now.astimezone(UTC28(Delta28(hours=3))).date())
    return name,{name+" review":{name+" observations":"Observed EAT;"+SPEC37[name]+";Notes"}}

def check37(db,pid,x):
    f=x.fields
    if x.signed and not any(f.get(k) for k in SPEC37[x.kind[:-7]].split(";")):
        raise HTTPException(422,"Enter a specialty finding before signing.")
    for k,v in f.items():
        if k.endswith(("(g)","(kg)","(cm)","(C)")) and v:
            if not re29.fullmatch(r"[0-9]{1,7}(?:[.][0-9]{1,3})?",v) or Decimal(v)<=0:
                raise HTTPException(422,"Check positive numeric measurements and units.")
    raw=f.get("Observed EAT","")
    if not re29.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2})?",raw):
        raise HTTPException(422,"Observation time required")
    try:at=Clock28.fromisoformat(raw+"+03:00")
    except ValueError:raise HTTPException(422,"Invalid observation time")
    start=db.scalar(sa.select(moves.c.at_time).where(moves.c.patient_id==pid,moves.c.seq==x.movement))
    if not start or at<start.replace(microsecond=0) or at>db.scalar(sa.select(sa.func.clock_timestamp())) or shift29(at)!=(x.day,x.shift):
        raise HTTPException(422,"Use an observation time within this location and shift.")

def context37(db,pid,dob,name,now):
    exists=lambda t:bool(db.scalar(sa.text("select to_regclass(:t)"),{"t":"public."+t}))
    result=dict(name=name,asof=now,birth=None,source=None,observations=[])
    def put(at,k,v,u=""):
        if v is not None and at<=now:result["observations"].append(dict(at=at,label=k,value=str(v),unit=u))
    if exists("newborn_links"):
        links=db.execute(sa.text("""SELECT l.id,o.birth_at FROM newborn_links l
            JOIN birth_outcomes o ON o.id=l.birth_outcome_id JOIN delivery_episodes d ON d.id=o.delivery_id
            WHERE l.newborn_patient_id=:pid AND l.maternal_patient_id=d.patient_id
            AND o.record_status='current' AND l.record_status='current' AND d.status='completed'
            AND o.outcome_code='live_birth' AND l.simulation_only AND o.simulation_only AND d.simulation_only"""),{"pid":pid}).all()
        if len(links)==1 and links[0][1] and links[0][1]<=now:
            link,birth=links[0]
            result.update(birth=birth,source="Birth outcome")
            if exists("neonatal_observations"):
                for at,r in db.execute(sa.text("""SELECT observed_at,readings FROM neonatal_observations
                  WHERE link_id=:link AND simulation_only AND observed_at>=:birth ORDER BY observed_at DESC"""),dict(link=link,birth=birth)):
                    keys=("apgar_appearance","apgar_pulse","apgar_grimace","apgar_activity","apgar_respiration")
                    if "minutes_after_birth" in r and all(k in r for k in keys):
                        put(at,"Apgar · "+str(r["minutes_after_birth"]["value"])+" min",sum(r[k]["value"] for k in keys),"/10")
                    for k in ("heart_rate","respiratory_rate","oxygen_saturation","grunting","retractions","nasal_flaring","apnoea","neonatal_tone","neonatal_weight","feeding_method","feeding_tolerance","body_temperature","head_circumference","recumbent_length"):
                        if k in r:put(at,k.replace("_"," ").capitalize(),r[k].get("value"),r[k].get("unit",""))
    if not result["birth"] and dob and exists("birth_details"):
        detail=db.execute(sa.text("SELECT local_birth_time,utc_offset_minutes FROM birth_details WHERE patient_id=:pid"),{"pid":pid}).first()
        if detail and None not in tuple(detail):
            birth=Clock28.combine(dob,detail[0],tzinfo=UTC28(Delta28(minutes=detail[1])))
            if birth<=now:result.update(birth=birth,source="Birth details")
    if name in ("Newborn","Paediatric") and exists("ward_readings"):
        for at,k,v,u in db.execute(sa.text("""SELECT p.observed_at,r.code,r.number_value,r.unit
            FROM ward_panels p JOIN ward_readings r ON r.panel_id=p.id
            WHERE p.patient_id=:pid AND p.simulation_only AND r.code IN ('birth_weight','neonatal_weight','weight','height','recumbent_length','head_circumference')
            ORDER BY p.observed_at DESC"""),{"pid":pid}):
            put(at,k.replace("_"," ").capitalize(),v,u)
    return result

# Each status change is a new signed snapshot, linked by the unique amends FK.
FLOW42={
 "Ward round":(["Team and disciplines","Findings","Actions","Responsible person","Review plan"],{
 "Planned":["Reviewed","Closed","Cancelled"],"Reviewed":["Reviewed","Closed","Cancelled"]}),
 "Specialist referral":(["Specialty","Clinical question","Requested priority","Relevant history","Consultation response"],{
 "Requested":["Accepted","Declined","Cancelled"],"Accepted":["Consulted","Cancelled"],"Consulted":["Closed"]}),
 "Emergency triage":(["Presentation","Assigned category","Assessment","Action taken","Disposition"],{
 "Waiting":["Reassessed","Seen","Closed"],"Reassessed":["Reassessed","Seen","Closed"],"Seen":["Reassessed","Closed"]}),
 "Outpatient appointment":(["Clinic","Provider","Appointment EAT","Reason for visit","Visit summary"],{
 "Booked":["Rescheduled","Arrived","Missed","Cancelled"],"Rescheduled":["Rescheduled","Arrived","Missed","Cancelled"],"Arrived":["In consultation","Cancelled"],"In consultation":["Completed"]})
}
def roles42(kind,status):
    if kind==BANK46:
        if status in ("Requested","Cancelled"):return ("Doctor",)
        if status in ("Verified","Rejected"):return ("LaboratoryVerifier",)
        if status in ("Completed","Stopped"):return ("Nurse",)
        return ("Laboratory",)
    if kind=="Emergency triage" and status in ("Waiting","Reassessed"):return ("Nurse","Doctor")
    if kind=="Outpatient appointment" and status in ("Booked","Rescheduled","Arrived","Cancelled","Missed"):return ("Administrator","Doctor")
    return ("Doctor",)

def active42():
    child=notes.alias()
    return sa.select(notes).where(notes.c.kind.in_(list(FLOW42)),notes.c.simulation_only.is_(True),
        ~sa.exists(sa.select(child.c.id).where(child.c.amends==notes.c.id).correlate(notes)))

def guard42(db,pid,x,fields,bed):
    kind=x.kind
    names,steps=FLOW42[kind]
    state=fields.get("Status")
    prev=None
    if x.amends:
        prev=db.execute(active42().where(notes.c.patient_id==pid,notes.c.kind==kind,notes.c.id==x.amends)).mappings().first()
        if not prev:raise HTTPException(409,"This entry has changed. Reload the patient.")
    allowed=steps.get(prev["fields"]["Status"],[]) if prev else [next(iter(steps))]
    if state not in allowed:raise HTTPException(409,"Unavailable workflow step.")
    required=names[:3]
    if kind=="Ward round":
        required=names[:4]
        if not prev and not bed:raise HTTPException(409,"An active stay is required.")
    if kind=="Specialist referral" and state=="Consulted":required=required+[names[-1]]
    if kind=="Emergency triage":
        if not prev and (bed or "").split("-")[0]!="ED":raise HTTPException(409,"Start triage in Emergency.")
        if prev and state!="Closed" and prev["movement"]!=x.movement:raise HTTPException(409,"Location changed. Close the previous encounter.")
        if state=="Closed":required=required+[names[-1]]
        if not prev and db.scalar(active42().with_only_columns(notes.c.id).where(notes.c.patient_id==pid,notes.c.kind==kind,notes.c.movement==x.movement).limit(1)):
            raise HTTPException(409,"Update the existing triage entry.")
    if kind=="Outpatient appointment":
        required=names[:4]
        if state=="Completed":required=names
        try:
            slot=Clock28.strptime(fields.get("Appointment EAT",""),"%Y-%m-%dT%H:%M").replace(tzinfo=UTC28(Delta28(hours=3)))
        except ValueError:raise HTTPException(422,"Provide a valid appointment date and time.")
        if slot.strftime("%Y-%m-%dT%H:%M")!=fields["Appointment EAT"]:raise HTTPException(422,"Use minute precision.")
        now=db.scalar(sa.select(sa.func.now()))
        if state in ("Booked","Rescheduled"):
            if slot<=now:raise HTTPException(422,"Choose a future appointment.")
            db.execute(sa.text("SELECT pg_advisory_xact_lock(428845)"))
            for row in db.execute(active42().where(notes.c.kind==kind)).mappings():
                f=row["fields"]
                if f["Status"] in steps and row["id"]!=x.amends and f["Appointment EAT"]==fields["Appointment EAT"] and (row["patient_id"]==pid or f["Provider"].casefold()==fields.get("Provider","").casefold()):
                    raise HTTPException(409,"Patient or provider already booked at this time.")
        elif any(fields.get(k)!=prev["fields"].get(k) for k in names[:3]):raise HTTPException(422,"Use Rescheduled to change the slot.")
        if state=="Missed" and slot>now:raise HTTPException(422,"Appointment has not started.")
    if kind in (THEATRE46,BANK46):guard46(db,pid,x,fields,prev,bed)
    if any(not fields.get(k) for k in required):raise HTTPException(422,"Required fields include "+", ".join(required))

@router.get("/coordination")
def queue42(response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    rows=db.execute(active42().order_by(notes.c.created.desc())).mappings()
    return dict(simulation_only=True,items=[dict(patient_id=r["patient_id"],kind=r["kind"],status=r["fields"]["Status"],created=r["created"],
        summary=(" · ".join(filter(None,[r["fields"].get("Unit reference"),r["fields"].get("Product")])) if r["kind"]==BANK46 else "") or (r["fields"]["Start EAT"]+" · "+r["fields"]["Theatre"] if r["kind"]==THEATRE46 else "") or r["fields"].get("Appointment EAT") or r["fields"].get("Specialty") or r["fields"].get("Assigned category") or r["fields"].get("Responsible person"))
        for r in rows if r["fields"]["Status"] in FLOW42[r["kind"]][1]])

THEATRE46="Theatre case"
BANK46="Blood bank"
FLOW42.update({
 THEATRE46:(["Procedure","Site","Surgeon","Theatre","Start EAT","End EAT","Preoperative review","Anaesthesia record","Operative findings","Recovery handover","Outcome"],{
 "Scheduled":["Rescheduled","Reviewed","Cancelled"],"Rescheduled":["Rescheduled","Reviewed","Cancelled"],"Reviewed":["In theatre","Cancelled"],"In theatre":["In theatre","Recovery","Aborted"],"Recovery":["Recovery","Closed"]}),
 BANK46:(["Product","Request reason","Priority","Unit reference","Laboratory record","Verification comments","Issue log","Outcome"],{
 "Requested":["Reserved","Cancelled"],"Reserved":["Verified","Rejected"],"Verified":["Issued","Rejected"],"Issued":["Completed","Returned","Stopped"]})
})
def guard46(db,pid,x,f,prev,bed):
    kind=x.kind
    state=f["Status"]
    old=prev["fields"] if prev else {}
    def need(*keys):
        missing=[k for k in keys if not f.get(k)]
        if missing:raise HTTPException(422,"Enter "+", ".join(missing))
    def freeze(keys):
        if any(old.get(k)!=f.get(k) for k in keys):raise HTTPException(422,"Keep previously signed fields unchanged.")
    names=FLOW42[kind][0]
    db.execute(sa.text("SELECT pg_advisory_xact_lock(464747)"))
    if kind==THEATRE46:
        need(*names[:6])
        if prev and state!="Rescheduled":freeze(names[:6])
        def parse(s):
            try:return Clock28.strptime(s,"%Y-%m-%dT%H:%M").replace(tzinfo=UTC28(Delta28(hours=3)))
            except ValueError:raise HTTPException(422,"Use valid theatre times.")
        start,end=parse(f["Start EAT"]),parse(f["End EAT"])
        if end<=start:raise HTTPException(422,"End must follow start.")
        if state in ("Scheduled","Rescheduled"):
            if start<=db.scalar(sa.select(sa.func.now())):raise HTTPException(422,"Choose a future start.")
            clean=lambda v:" ".join(v.casefold().split())
            for r in db.execute(active42().where(notes.c.kind==kind)).mappings():
                g=r["fields"]
                if r["id"]==x.amends or g["Status"] not in FLOW42[kind][1]:continue
                if start<parse(g["End EAT"]) and parse(g["Start EAT"])<end and (r["patient_id"]==pid or any(clean(f[k])==clean(g[k]) for k in ("Theatre","Surgeon"))):
                    raise HTTPException(409,"Patient, surgeon or theatre already booked during this interval.")
        if state=="Reviewed":need(names[6])
        if state in ("In theatre","Recovery","Aborted","Closed"):need(names[6],names[7])
        if state=="Closed":need(names[8],names[9])
        if state=="In theatre":
            if not bed:raise HTTPException(409,"Start an admission or visit first.")
            need(names[7])
        if state=="Recovery":need(*names[7:10])
        if state in ("Closed","Aborted"):need(names[-1])
        return
    if prev:freeze(names[:3])
    ref=f.get("Unit reference","")
    if state in ("Requested","Cancelled"):
        if any(f.get(k) for k in names[3:]):raise HTTPException(422,"The laboratory assigns the unit later.")
        return
    if not re29.fullmatch(r"SIM-BB-[A-Z0-9-]{1,32}",ref):raise HTTPException(422,"Use a synthetic SIM-BB- unit reference.")
    if state=="Reserved":
        if any(f.get(k) for k in names[5:]):raise HTTPException(422,"Complete later stages separately.")
        need(names[4])
        if db.scalar(sa.select(notes.c.id).where(notes.c.kind==BANK46,notes.c.fields["Unit reference"].as_string()==ref).limit(1)) or db.scalar(sa.select(assessments.c.id).where(assessments.c.kind=="Blood transfusion",assessments.c.fields["Unit reference"].as_string()==ref).limit(1)):
            raise HTTPException(409,"Unit reference already used. Use a new simulation reference.")
    else:
        freeze(names[3:5])
        if state=="Verified":
            need(names[5])
            if f.get(names[6]) or f.get(names[7]):raise HTTPException(422,"Complete issue later.")
        if state=="Issued":
            freeze(names[:6]);need(names[6])
            if not bed:raise HTTPException(409,"Current stay required for issue.")
            if f.get(names[-1]):raise HTTPException(422,"Outcome is recorded later.")
        if state in ("Completed","Stopped","Returned","Rejected"):
            need(names[-1])
            freeze(names[:7])
            linked=linked46(db,pid,ref)
            if state=="Completed" and not linked:raise HTTPException(409,"Sign the matching nursing transfusion chart first.")
            if state=="Returned" and linked:raise HTTPException(409,"Nursing documentation exists. Review the recorded outcome.")

def linked46(db,pid,ref):
    a=assessments.alias()
    return db.scalar(sa.select(assessments.c.id).where(assessments.c.patient_id==pid,assessments.c.kind=="Blood transfusion",assessments.c.signed.is_(True),assessments.c.fields["Unit reference"].as_string()==ref,
        ~sa.exists(sa.select(a.c.id).where(a.c.amends==assessments.c.id,a.c.signed.is_(True)).correlate(assessments))).limit(1))

def nurse46(db,pid,x):
    ref=x.fields.get("Unit reference","")
    if x.amends:
        prior=db.execute(sa.select(assessments).where(assessments.c.id==x.amends,assessments.c.patient_id==pid)).mappings().first()
        if prior and prior["signed"] and prior["fields"].get("Unit reference","").upper().startswith("SIM-BB-") and prior["fields"].get("Unit reference")!=ref:
            raise HTTPException(409,"Keep the original signed reference.")
    if not ref.upper().startswith("SIM-BB-"):return
    db.execute(sa.text("SELECT pg_advisory_xact_lock(464747)"))
    record=db.execute(active42().where(notes.c.kind==BANK46,notes.c.patient_id==pid,notes.c.fields["Unit reference"].as_string()==ref)).mappings().first()
    if not record or record["fields"]["Status"]!="Issued" or record["fields"]["Product"]!=x.fields.get("Product"):
        raise HTTPException(409,"Use this patient's issued product and reference.")
    admission=db.scalar(sa.select(sa.func.max(moves.c.seq)).where(moves.c.patient_id==pid,moves.c.action=="admit"))
    if admission is None or record["movement"]<admission:raise HTTPException(409,"The issue belongs to a previous stay.")
    if x.signed:
        at=Clock28.fromisoformat(x.fields["Observed EAT"]+"+03:00")
        if at<record["created"].replace(microsecond=0):raise HTTPException(422,"Observation predates issue.")
        existing=linked46(db,pid,ref)
        if existing and existing!=x.amends:raise HTTPException(409,"Amend the signed entry instead of duplicating it.")

from app.models.ward_admissions import ledger48

class Entry48(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    simulation_only:Literal[True]
    version:StrictInt=Field(ge=0)
    action:Literal["Medicine","Supply","Equipment","Restock","Issue supplies","Write off","Allocate","Return","Service","Release","Charge","Payment","Claim","Insurer payment","Reject claim"]
    patient_id:UUID|None=None
    code:str=Field(default="",max_length=40)
    label:str=Field(default="",max_length=120)
    note:str=Field(min_length=1,max_length=240)
    quantity:StrictInt=Field(default=1,ge=1,le=100000)
    minimum:StrictInt=Field(default=0,ge=0,le=100000)
    expiry:str=Field(default="",max_length=10)
    amount:str=Field(default="0",max_length=12)
    form:str=Field(default="",max_length=80)
    strength:str=Field(default="",max_length=24)
    unit:str=Field(default="",max_length=40)

def cents48(s):
    if not re29.fullmatch(r"[0-9]{1,8}(?:[.][0-9]{1,2})?",s):raise HTTPException(422,"Use KES with at most two decimal places.")
    return int(Decimal(s)*100)

def day48(db):
    return db.scalar(sa.text("SELECT (clock_timestamp() AT TIME ZONE 'Africa/Nairobi')::date::text"))

def snapshot48(db,pid=None,lock=False):
    if lock:db.execute(sa.text("SELECT pg_advisory_xact_lock(485050)"))
    lots={}
    receipts=[]
    claims={}
    balance=version=0
    log=[]
    for r in db.execute(sa.select(ledger48).order_by(ledger48.c.seq)).mappings():
        version=r["seq"]
        d=r["detail"]
        k=d["code"]
        action=d["action"]
        row=dict(**d,id=r["id"],at=r["created"],actor=r["actor"])
        if r["patient_id"] is not None:
            if pid==r["patient_id"]:
                receipts.append(row)
                balance+=d["delta"]
                if action=="Claim":claims[k]=d["cents"]
                elif action in ("Reject claim","Insurer payment"):claims.pop(k,None)
            if action!="Dispense":continue
        log.append({key:row[key] for key in ["at","actor","action","code","quantity","note"]})
        if action in ("Medicine","Supply","Equipment"):
            lots[k]=dict(d,state="Available",location=d["note"])
        elif action=="Restock":lots[k]["quantity"]+=d["quantity"]
        elif action in ("Issue supplies","Write off","Dispense"):lots[k]["quantity"]-=d["quantity"]
        else:lots[k].update(state={"Service":"In service workshop","Return":"Available","Allocate":"Allocated","Release":"Available"}[action],location=d["note"])
    return dict(simulation_only=True,patient_id=pid,version=version,today=day48(db),lots=list(lots.values()) if pid is None else [],log=log[::-1] if pid is None else [],balance=balance,claims=claims,entries=receipts[::-1])

@router.get("/operations48")
def read48(response:Response,patient_id:UUID|None=None,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    return snapshot48(db,patient_id)

@router.post("/operations48",status_code=201)
def post48(x:Entry48,request:Request,response:Response,key:UUID=Header(alias="Idempotency-Key"),db:Session=Depends(get_db)):
    with db.begin():
        a=x.action
        pid=x.patient_id
        code=x.code.upper()
        bill=a in ("Charge","Payment","Claim","Insurer payment","Reject claim")
        if bill!=(pid is not None) or not key.int or chr(0) in x.model_dump_json().replace("\\u0000",chr(0)):raise HTTPException(422,"Check patient and input.")
        if bill and not db.scalar(sa.select(patients.c.is_active).where(patients.c.id==pid).with_for_update()):raise HTTPException(409,"Active simulation patient required.")
        snap=snapshot48(db,pid,True)
        lot=next((v for v in snap["lots"] if v["code"]==code),None)
        role="Pharmacist" if a=="Medicine" or a in ("Restock","Write off") and lot and lot["action"]=="Medicine" else "Administrator"
        actor=actor_for(request,(role,))
        old=db.execute(sa.select(ledger48).where(ledger48.c.id==key)).mappings().first()
        payload=x.model_dump(mode="json")
        if old:
            if old["actor"]!=actor or old["detail"].get("request")!=payload:raise HTTPException(409,"Retry changed.")
            response.status_code=200
            return dict(id=key,simulation_only=True)
        if snap["version"]!=x.version:raise HTTPException(409,"Records changed. Refresh and review.")
        if not re29.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,39}",code):raise HTTPException(422,"Enter a unique reference with letters, digits or . - _")
        cents=cents48(x.amount)
        delta=0
        if bill:
            entries=snap["entries"]
            if a in ("Reject claim","Insurer payment"):
                if code not in snap["claims"]:raise HTTPException(409,"Select a pending claim reference.")
                cents=snap["claims"][code]
                if a=="Insurer payment":delta=-cents
            else:
                if any(r["code"]==code for r in entries):raise HTTPException(409,"Patient reference already recorded.")
                if not cents:raise HTTPException(422,"Enter a positive amount.")
                if a!="Charge" and cents>snap["balance"]-sum(snap["claims"].values()):raise HTTPException(409,"Amount exceeds the unclaimed balance.")
                delta={"Charge":cents,"Payment":-cents,"Claim":0}[a]
        elif a in ("Medicine","Supply","Equipment"):
            if lot or not x.label:raise HTTPException(409,"Enter a name and unused stock reference.")
            if a=="Equipment" and x.quantity!=1:raise HTTPException(422,"Use one asset per reference.")
            if x.expiry or a=="Medicine":
                try:valid=Clock28.strptime(x.expiry,"%Y-%m-%d").date().isoformat()==x.expiry and x.expiry>=snap["today"]
                except ValueError:valid=False
                if not valid:raise HTTPException(422,"Choose an unexpired lot.")
            if a=="Medicine" and (not code.startswith("RX-") or not x.form or not x.unit or not re29.fullmatch(r"[0-9]{1,7}(?:[.][0-9]{1,6})?",x.strength) or Decimal(x.strength)<=0):
                raise HTTPException(422,"Use RX- batch, form, dose quantity and unit.")
        elif not lot:raise HTTPException(409,"Unknown lot or asset.")
        elif lot["action"]=="Equipment":
            if a not in {"Available":["Service","Allocate"],"Allocated":["Return"],"In service workshop":["Release"]}[lot["state"]]:raise HTTPException(409,"Check equipment state.")
        else:
            if a not in ("Restock","Issue supplies","Write off") or a=="Issue supplies" and lot["action"]!="Supply":raise HTTPException(422,"Check stock action.")
            if a!="Restock" and lot["quantity"]<x.quantity:raise HTTPException(409,"Insufficient stock.")
            if a!="Write off" and lot["expiry"] and lot["expiry"]<snap["today"]:raise HTTPException(409,"Expired lot.")
        detail=dict(payload,code=code,delta=delta,cents=cents,request=payload)
        db.execute(ledger48.insert().values(id=key,patient_id=pid,actor=actor,detail=detail,seq=x.version+1,simulation_only=True))
    return dict(id=key,simulation_only=True)

def consume48(db,payload,key,actor):
    snap=snapshot48(db,lock=True)
    row=next((v for v in med_rows(db,[payload.patient_id]) if v["id"]==payload.slot),None)
    if not row:raise HTTPException(409,"Order unavailable.")
    choices=[v for v in snap["lots"] if v["action"]=="Medicine" and v["label"].casefold()==row["agent"].casefold()]
    code=payload.batch.upper()
    if not choices and not code.startswith("RX-"):return
    lot=next((v for v in choices if v["code"]==code),None)
    if not lot or lot["quantity"]<1 or lot["expiry"]<snap["today"]:raise HTTPException(409,"Select an available matching pharmacy batch.")
    if Decimal(lot["strength"])!=Decimal(str(row["quantity"])) or lot["unit"]!=(row.get("dose_unit") or "demo units") or lot["form"]!=(row.get("form") or "Unspecified"):
        raise HTTPException(409,"Prepacked dose, form or unit mismatch.")
    db.execute(ledger48.insert().values(id=key,seq=snap["version"]+1,patient_id=payload.patient_id,actor=actor,simulation_only=True,
        detail=dict(action="Dispense",label=lot["label"],quantity=1,note=lot["label"],code=code,cents=lot["cents"],delta=lot["cents"],slot=str(payload.slot))))

@router.get("/stock50")
def stock50(response:Response,db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    snap=snapshot48(db)
    keys=("action","code","label","strength","unit","form","expiry","quantity","minimum","cents")
    return dict(simulation_only=True,today=snap["today"],version=snap["version"],
        lots=[{k:l[k] for k in keys} for l in snap["lots"] if l["action"] in ("Medicine","Supply")])
