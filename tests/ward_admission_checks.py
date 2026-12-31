"""Run against an isolated WardLight test cluster only."""
from uuid import uuid4
from datetime import date
from pathlib import Path
import sqlalchemy as sa


def run_wards(engine,data):
    from app.models import Patient
    from app.main import app
    from fastapi.testclient import TestClient
    a,b=uuid4(),uuid4()
    with engine.begin() as c:
        if engine.url.database!="wardlight_postpartum_test" or not data.parent.name.startswith("wardlight_postpartum_") or Path(c.exec_driver_sql("show data_directory").scalar_one()).resolve()!=data:
            raise RuntimeError("Temporary cluster required")
        for p in (a,b):
            c.execute(Patient.__table__.insert().values(id=p,medical_record_number="MRN-"+p.hex[:16].upper(),
                first_name="Synthetic",last_name="Bedtest",sex="Female",date_of_birth=date(1990,1,1),is_active=True))
    from unittest.mock import patch
    keys={r:dict(name="Test",key=uuid4().hex) for r in ("Doctor","Nurse","Pharmacist")}
    with patch("app.routers.ward_admissions.role_keys",return_value=keys),TestClient(app) as client:
        def send(p,action,version,origin,dest,status,key=None,sim=True):
            res=client.post("/hospital/movements",headers={"Idempotency-Key":str(key or uuid4())},
              json=dict(patient_id=str(p),action=action,version=version,origin=origin,destination=dest,
                        simulation_only=sim,recorded_by="Test",reason="Ward test"))
            assert res.status_code==status,(res.status_code,res.text)
        key=uuid4()
        send(a,"admit",0,None,"ED-01",422,sim=False)
        send(a,"admit",0,None,"ED-01",201,key)
        send(a,"admit",0,None,"ED-01",200,key)
        send(a,"admit",0,None,"ED-02",409,key)
        send(b,"admit",0,None,"ED-01",409)
        send(a,"transfer",0,"ED-01","ICU-01",409)
        send(a,"transfer",1,"ED-02","ICU-01",409)
        send(a,"transfer",1,"ED-01","ICU-01",201)
        send(b,"admit",0,None,"ED-01",201)
        send(b,"transfer",1,"ED-01","ICU-01",409)
        send(b,"discharge",1,"ED-01",None,201)
        board=client.get("/hospital/wards").json()
        assert len(set(x["unit"] for x in board["beds"]))==15
        assert {x["id"]:x["bed"] for x in board["people"] if x["bed"]}=={str(a):"ICU-01"}
        assert [r["action"] for r in client.get("/hospital/movements/"+str(a)).json()["items"]]==["transfer","admit"]
        def state(bed,version,value,status):
            r=client.post("/hospital/beds/"+bed,json=dict(version=version,state=value,recorder="Test",reason="Test hold",simulation_only=True))
            assert r.status_code==status,(r.status_code,r.text)
        state("ICU-01",0,"maintenance",409)
        state("ED-01",0,"cleaning",201)
        state("ED-01",0,"available",409)
        send(b,"admit",2,None,"ED-01",409)
        state("ED-01",1,"maintenance",201)
        send(a,"transfer",2,"ICU-01","ED-01",409)
        state("ED-01",2,"reserved",201)
        send(b,"admit",2,None,"ED-01",409)
        latest=client.get("/hospital/wards").json()
        assert next(x for x in latest["beds"] if x["code"]=="ED-01")["state"]=="reserved"
        state("ED-01",3,"available",201)
        send(b,"admit",2,None,"ED-01",201)
        send(b,"discharge",3,"ED-01",None,201)
        print("PASS | Occupied bed protection, stale status, blocked admissions, release and reuse")
        def nursing_post(patient,move,version,kind,expected=201,key=None,**values):
            payload=dict(patient_id=str(patient),movement=move,version=version,kind=kind,
                         day="2026-12-31",shift="Night",author="Demo",body="Demo entry",simulation_only=True)
            payload.update(values)
            res=client.post("/hospital/nursing",headers={"Idempotency-Key":str(key or uuid4())},json=payload)
            assert res.status_code==expected,(res.status_code,res.text)
            if expected<300:return res.json()["id"]
        due="2026-12-31T22:00:00+03:00"
        key=uuid4()
        nursing_post(a,2,0,"assign",key=key)
        nursing_post(a,2,0,"assign",200,key=key)
        nursing_post(a,2,0,"note",409,key=key)
        nursing_post(a,2,1,"note",422,simulation_only=False)
        nursing_post(a,1,1,"note",409)
        nursing_post(a,2,1,"note")
        nursing_post(a,2,2,"sbar",422)
        nursing_post(a,2,2,"sbar",background="B",assessment="A",recommendation="R")
        nursing_post(a,2,3,"observation",422,due="2026-12-31T12:00:00")
        job=nursing_post(a,2,3,"observation",due=due)
        nursing_post(a,2,4,"complete",target=job)
        nursing_post(a,2,5,"cancel",409,target=job)
        task=nursing_post(a,2,5,"task",due=due)
        nursing_post(b,4,0,"note",409)
        send(b,"admit",4,None,"ED-02",201)
        nursing_post(b,5,0,"complete",409,target=task)
        from datetime import datetime,timedelta,timezone
        def med(patient,movement,version,kind,status=201,key=None,**fields):
            body=dict(patient_id=str(patient),movement=movement,version=version,kind=kind,
                      author="Demo",note="Synthetic example",simulation_only=True)
            body.update(fields)
            result=client.post("/hospital/emar",headers={"X-Ward-Key":keys["Doctor" if kind=="order" else "Nurse"]["key"],"Idempotency-Key":str(key or uuid4())},json=body)
            assert result.status_code==status,(result.status_code,result.text)
            if status<300:return result.json()["id"]
        slot=dict(agent="Demo A",quantity=2,route="Simulated",due=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat())
        k=uuid4()
        med(a,2,0,"order",422,**dict(slot,quantity=0))
        med(a,2,0,"order",422,**dict(slot,agent="Unsupported"))
        med(a,2,0,"order",422,**dict(slot,due="2030-01-01T10:00:00"))
        med(a,2,0,"order",422,**slot,simulation_only=False)
        med(a,2,0,"order",409,**dict(slot,due="2001-01-01T10:00:00Z"))
        job=med(a,2,0,"order",key=k,**slot)
        assert job==med(a,2,0,"order",200,key=k,**slot)
        med(a,2,0,"order",409,key=k,**dict(slot,quantity=3))
        med(a,2,1,"missed",409,target=job)
        med(b,5,0,"given",409,target=job)
        med(a,2,1,"retract",409,target=job)
        def dispense(patient,mv,slot,status=201,role="Pharmacist",key=None):
            reply=client.post("/hospital/pharmacy",headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(key or uuid4())},
                json=dict(patient_id=str(patient),slot=str(slot),movement=mv,batch="Synthetic",simulation_only=True))
            assert reply.status_code==status,(reply.status_code,reply.text)
        med(a,2,1,"given",409,target=job)
        dispense(a,2,job,403,"Nurse")
        dispense(a,2,job,403,"Doctor")
        dispense(b,5,job,409)
        dispense(a,1,job,409)
        issue_key=uuid4()
        dispense(a,2,job,key=issue_key)
        dispense(a,2,job,200,key=issue_key)
        dispense(a,2,job,409)
        assert next(o for o in client.get("/hospital/pharmacy").json()["orders"] if o["id"]==job)["issue"]["batch"]=="Synthetic"
        given=med(a,2,1,"given",target=job)
        med(a,2,2,"withheld",409,target=job)
        corrected=med(a,2,2,"withheld",target=given)
        med(a,2,3,"refused",target=corrected)
        allergy=med(a,2,4,"allergy",agent="Fictional allergen")
        med(a,2,5,"retract",target=allergy)
        med(a,2,6,"order",**slot)
        old_slot=med(b,5,0,"order",**slot)
        carried=med(b,5,1,"allergy",agent="Synthetic agent")
        old=nursing_post(b,5,0,"task",due=due)
        send(b,"transfer",5,"ED-02","ED-03",201)
        assert len(client.get("/hospital/emar/ward/ED").json()["items"])==2
        med(b,5,2,"given",409,target=old_slot)
        nursing_post(b,5,1,"note",409)
        assert client.get("/hospital/station/ED").json()["items"][0]["id"]==old
        send(b,"discharge",6,"ED-03",None,201)
        send(b,"admit",7,None,"ED-02",201)
        assert [e["id"] for e in client.get("/hospital/emar/ward/ED").json()["items"]]==[carried]
        med(b,8,2,"given",409,target=old_slot)
        med(b,8,2,"retract",target=carried)
        assert len(client.get("/hospital/emar/history/"+str(b)).json()["items"])==3
        print("PASS | Medication orders, retries, ownership, corrections, allergy continuity and admission boundaries")
        nursing_post(b,8,1,"complete",409,target=old)
        assert not client.get("/hospital/station/ED").json()["items"]
        assert len(client.get("/hospital/nursing/"+str(b)).json()["items"])==1
        def plan(action,role="Doctor",status=201,**fields):
            snap=client.get("/hospital/prescriptions/"+str(b)).json()
            body=dict(patient_id=str(b),movement=8,version=snap["version"],revision=snap["revision"],reason="Simulation",
                      simulation_only=True,action=action)
            body.update(fields)
            headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(uuid4())}
            result=client.post("/hospital/prescriptions",headers=headers,json=body)
            assert result.status_code==status,(result.status_code,result.text)
            if status==201:
                assert client.post("/hospital/prescriptions",headers=headers,json=body).status_code==200
            return client.get("/hospital/prescriptions/"+str(b)).json()
        start=datetime.now(timezone.utc)+timedelta(days=1)
        spec=dict(agent="Demo A",quantity=3,route="Test",first=start.isoformat(),count=3,hours=2)
        plan("prescribe","Nurse",403,**spec)
        plan("prescribe",status=422,**dict(spec,hours=0))
        plan("prescribe",status=422,duration=12,**spec)
        chart=plan("prescribe",duration=6,form="Demo tablet",**spec)
        assert chart["courses"][0]["form"]=="Demo tablet"
        course=chart["courses"][0]
        sid=course["series"]
        assert len(course["pending"])==3
        dispense(b,8,course["pending"][0])
        dispense(b,8,course["pending"][1])
        med(b,8,chart["version"],"given",target=course["pending"][0])
        plan("modify",series=sid,status=409,version=chart["version"],**spec)
        chart=plan("modify",series=sid,**dict(spec,agent="Demo B",quantity=4,route="Changed",hours=4))
        dispense(b,8,course["pending"][2],409)
        fresh=chart["courses"][0]["pending"][0]
        med(b,8,chart["version"],"given",409,target=fresh)
        assert chart["courses"][0]["agent"]=="Demo B"
        plan("hold",series=sid)
        plan("hold",series=sid,status=409)
        plan("acknowledge",series=sid,status=403)
        plan("acknowledge","Nurse",series=sid)
        plan("acknowledge","Nurse",409,series=sid)
        plan("resume",series=sid,first=start.isoformat(),hours=2,count=2)
        plan("renew",series=sid,first=start.isoformat(),hours=2,count=2,status=422)
        chart=plan("renew",series=sid,first=(start+timedelta(days=1)).isoformat(),hours=2,count=2)
        assert len(chart["courses"][0]["pending"])==4
        chart=plan("discontinue",series=sid)
        assert chart["courses"][0]["state"]=="stopped" and not chart["courses"][0]["pending"]
        assert plan("reconcile")["events"][0]["detail"]["reviewed"][0]["series"]==sid
        assert any(e["kind"]=="given" for e in client.get("/hospital/emar/history/"+str(b)).json()["items"])
        print("PASS | Simulated role controls, repeats, replacement, hold, resume, renewal, acknowledgement and reconciliation")
        first=(datetime.now(timezone.utc)+timedelta(days=2)).replace(hour=5,minute=0,second=0,microsecond=0)
        bd=dict(agent="Ceftriaxone",dose_unit="g",quantity=1,route="IV",form="Injection",count=10,hours=0,
                duration=120,first=first.isoformat(),bd_second="19:30")
        plan("prescribe",status=422,**dict(bd,bd_second="07:00"))
        plan("prescribe",status=422,**dict(bd,count=9))
        plan("prescribe",status=422,**dict(bd,dose_unit=None))
        plan("prescribe",status=422,**dict(bd,agent="Unknown"))
        order=plan("prescribe",**bd)
        doses=[o for o in client.get("/hospital/pharmacy").json()["orders"] if o["patient_id"]==str(b) and o["agent"]=="Ceftriaxone"]
        assert len(doses)==10 and all(o["dose_unit"]=="g" and o["quantity"]==1 for o in doses)
        assert [datetime.fromisoformat(o["due"]) for o in doses]==[first+timedelta(days=i//2,minutes=690*(i%2)) for i in range(10)]
        print("PASS | Catalogue, unit and BD schedule preservation across five simulation days")
        send(b,"discharge",8,"ED-02",None,201)
        nursing_post(a,2,6,"cancel",target=task)
        assert len(client.get("/hospital/station/ICU").json()["items"])==7
        print("PASS | Nursing history, shifts, SBAR, retries, transfer, task ownership and readmission")
    for table in ("ward_dispenses","ward_rx_events","ward_medication_log","ward_nursing","ward_occupancy","ward_movements","ward_bed_events"):
        try:
            with engine.begin() as c:c.exec_driver_sql("DELETE FROM "+table)
        except sa.exc.IntegrityError as e:assert e.orig.sqlstate=="23514"
        else:raise AssertionError("Direct delete allowed")
    print("PASS | Bed reuse, conflict rollback, movement versions, retry, transfer, discharge and history")
