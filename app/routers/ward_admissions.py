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
    kind:Literal["order","allergy","retract","given","withheld","refused","missed","cancelled"]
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
    role=("Doctor",) if payload.kind in ("order","cancelled") else ("Nurse","Doctor") if payload.kind in ("allergy","retract") else ("Nurse",)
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
            else:db.execute(dispenses.insert().values(**values))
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
    return dict(simulation_only=True,people=roster,orders=sorted(queue,key=lambda e:e["due"]),allergies=allergies)
