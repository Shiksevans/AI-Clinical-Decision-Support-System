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
    with TestClient(app) as client:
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
    for table in ("ward_occupancy","ward_movements","ward_bed_events"):
        try:
            with engine.begin() as c:c.exec_driver_sql("DELETE FROM "+table)
        except sa.exc.IntegrityError as e:assert e.orig.sqlstate=="23514"
        else:raise AssertionError("Direct delete allowed")
    print("PASS | Bed reuse, conflict rollback, movement versions, retry, transfer, discharge and history")
