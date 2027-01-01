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
    keys={r:dict(name="Test",key=uuid4().hex) for r in ("Doctor","Nurse","Pharmacist","Administrator","Laboratory","LaboratoryVerifier","Radiology","RadiologyVerifier")}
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
        assert len(set(x["unit"] for x in board["beds"]))==28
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
            result=client.post("/hospital/emar",headers={"X-Ward-Key":keys["Pharmacist" if kind=="collected" else "Doctor" if kind=="order" else "Nurse"]["key"],"Idempotency-Key":str(key or uuid4())},json=body)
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
        def dispense(patient,mv,slot,status=201,role="Pharmacist",key=None,batch="Synthetic"):
            reply=client.post("/hospital/pharmacy",headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(key or uuid4())},
                json=dict(patient_id=str(patient),slot=str(slot),movement=mv,batch=batch,simulation_only=True))
            assert reply.status_code==status,(reply.status_code,reply.text)
        med(a,2,1,"given",409,target=job)
        dispense(a,2,job,403,"Nurse")
        dispense(a,2,job,403,"Doctor")
        dispense(b,5,job,409)
        dispense(a,1,job,409)
        def snap48(pid=None):
            return client.get("/hospital/operations48",params={"patient_id":str(pid)} if pid else {}).json()
        def post48(action,code,status=201,role="Administrator",**kw):
            raw=dict(version=snap48()["version"],simulation_only=True,action=action,code=code,note="Synthetic",**kw)
            headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(uuid4())}
            res=client.post("/hospital/operations48",json=raw,headers=headers)
            assert res.status_code==status,(res.status_code,res.text)
            if status==201:assert client.post("/hospital/operations48",json=raw,headers=headers).status_code==200
        post48("Medicine","RX-A",403)
        post48("Medicine","RX-A",role="Pharmacist",label="Demo A",expiry="2099-01-01",strength="2",unit="demo units",form="Unspecified",amount="20.55")
        dispense(a,2,job,409)
        issue_key=uuid4()
        dispense(a,2,job,key=issue_key,batch="RX-A")
        dispense(a,2,job,200,key=issue_key,batch="RX-A")
        dispense(a,2,job,409)
        assert next(o for o in client.get("/hospital/pharmacy").json()["orders"] if o["id"]==job)["issue"]["batch"]=="RX-A"
        assert snap48(a)["balance"]==2055 and not snap48(b)["entries"] and snap48()["lots"][0]["quantity"]==0
        post48("Supply","SUP",label="Gauze",quantity=3)
        post48("Issue supplies","SUP",409,quantity=4)
        post48("Issue supplies","SUP",quantity=2)
        post48("Equipment","EQ",label="Monitor")
        post48("Allocate","EQ")
        post48("Allocate","EQ",409)
        for op48 in ["Return","Service","Release"]:post48(op48,"EQ")
        post48("Claim","CL",patient_id=str(a),amount="15")
        post48("Payment","R1",409,patient_id=str(a),amount="6")
        post48("Insurer payment","CL",patient_id=str(a))
        post48("Payment","R1",patient_id=str(a),amount="5.55")
        assert snap48(a)["balance"]==0
        print("PASS | Atomic stock, roles, retry, asset lifecycle, claims and patient accounts")
        stock50=client.get("/hospital/stock50")
        assert stock50.headers["cache-control"]=="no-store"
        lots50=stock50.json()["lots"]
        assert {v["code"]:v["quantity"] for v in lots50}=={"RX-A":0,"SUP":1}
        assert all(not {"patient_id","note","request","actor"}.intersection(v) for v in lots50)
        print("PASS | Stock projection, no patient data, zero and remaining supplies")
        med(a,2,1,"collected",409,target=job)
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
        first48=next(o for o in client.get("/hospital/pharmacy").json()["orders"] if o["id"]==course["pending"][0])
        post48("Medicine","RX-B",role="Pharmacist",label="Demo A",quantity=2,expiry="2099-01-01",strength="3",unit=first48.get("dose_unit") or "demo units",form="Demo tablet")
        dispense(b,8,course["pending"][0],batch="RX-B")
        dispense(b,8,course["pending"][1],batch="RX-B")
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
        departments=client.get("/hospital/pharmacy").json()["units"]
        assert len(departments)==28 and any(u["unit"]=="DENT" and u["outpatient"] for u in departments)
        assert sum(x["unit"]=="NICU" for x in board["beds"])==8
        assert sum(x["unit"]=="PAED" for x in board["beds"])==12
        send(b,"admit",9,None,"DENT-01",201)
        send(b,"transfer",10,"DENT-01","ICU-03",409)
        ver=next(p["chart_version"] for p in client.get("/hospital/pharmacy").json()["people"] if p["id"]==str(b))
        dental=med(b,10,ver,"order",**slot)
        med(b,10,ver+1,"collected",409,target=dental)
        dispense(b,10,dental,409)
        post48('Restock','RX-A',role='Pharmacist')
        dispense(b,10,dental,batch='RX-A')
        collection=med(b,10,ver+1,"collected",target=dental)
        med(b,10,ver+2,"given",409,target=collection)
        assert all(x["id"]!=dental for x in client.get("/hospital/pharmacy").json()["orders"])
        send(b,"discharge",10,"DENT-01",None,201)
        print("PASS | Unit directory, outpatient separation, dispensing and collection")
        nursing_post(a,2,6,"cancel",target=task)
        assert len(client.get("/hospital/station/ICU").json()["items"])==7
        admin={"X-Ward-Key":keys["Administrator"]["key"],"X-Resources-Confirmed":"yes"}
        body=dict(unit="MEDM",label="Male medical ward",department="Medicine",amount=5,expected=16,
            resource="Bed",section="Room 2",term="Temporary",reason="Simulation",confirmed=True,simulation_only=True)
        def expand(payload,expected,k=None,headers=admin):
            r=client.post("/hospital/capacity",headers={**headers,"Idempotency-Key":str(k or uuid4())},json=payload)
            assert r.status_code==expected,(r.status_code,r.text)
            return r.json()
        expand(body,403,headers={"X-Ward-Key":keys["Doctor"]["key"]})
        expand(dict(body,confirmed=False),422)
        ident=uuid4()
        added=expand(body,201,ident)
        assert added["codes"]==[f"MEDM-{n}" for n in range(17,22)]
        assert expand(body,200,ident)==added
        expand(body,409)
        expand(dict(body,amount=3),409,ident)
        def status_change(code,version,state,expected,headers=admin):
            r=client.post("/hospital/beds/"+code,headers=headers,json=dict(version=version,state=state,reason="Test",recorder="Test",simulation_only=True))
            assert r.status_code==expected,(r.status_code,r.text)
        status_change("ICU-01",0,"inactive",409)
        status_change("MEDM-21",0,"inactive",403,{})
        status_change("MEDM-21",0,"inactive",201)
        send(b,"admit",11,None,"MEDM-21",409)
        status_change("MEDM-21",1,"available",403,{})
        status_change("MEDM-21",1,"available",201)
        send(b,"admit",11,None,"MEDM-21",201)
        send(b,"discharge",12,"MEDM-21",None,201)
        assert len(client.get("/hospital/capacity/MEDM").json())==3
        expand(dict(body,unit="XOPTEST",expected=0,label="Simulation clinic",department="Demo",amount=1),201)
        send(b,"admit",13,None,"XOPTEST-01",201)
        send(b,"transfer",14,"XOPTEST-01","MEDM-19",409)
        send(b,"discharge",14,"XOPTEST-01",None,201)
        assert any(x["unit"]=="XOPTEST" and x["outpatient"] for x in client.get("/hospital/pharmacy").json()["units"])
        print("PASS | Capacity controls, retries, admission locks, audit and new outpatient units")
        def record(pid):return client.get("/hospital/records/"+str(pid)).json()
        def write(pid,body,status=201,key=None,role="Doctor"):
            r=client.post("/hospital/records/"+str(pid),json=body,headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(key or uuid4())})
            assert r.status_code==status,(r.status_code,r.text)
            return r.json()
        base=dict(kind="Consultation",fields={"Duration":"Synthetic"},author="Demo",simulation_only=True,version=0,movement=2)
        write(a,base,403,role="Nurse")
        write(a,dict(base,fields={}),422)
        write(a,dict(base,simulation_only=False),422)
        write(a,dict(base,movement=1),409)
        nid=uuid4()
        write(a,base,key=nid)
        write(a,base,200,nid)
        write(a,dict(base,author="Other"),409,nid)
        write(a,base,409)
        amendment=dict(base,version=1,amends=str(nid),reason="Updated",fields={"Duration":"Updated"})
        write(b,dict(amendment,version=0,movement=15),409)
        write(a,amendment)
        write(a,dict(amendment,version=2),409)
        assert record(a)["items"][1]["fields"]==base["fields"] and record(b)["items"]==[]
        write(a,dict(base,version=2,kind="Investigation request",fields={"Type":"Laboratory","Investigation":"Demo","Indication":"Synthetic"}))
        write(a,dict(base,version=3,kind="Progress note",fields={"Progress":"Training"}))
        write(a,dict(base,version=4,kind="Discharge summary",fields={"Follow-up":"Demo"}))
        assert record(a)["version"]==5 and record(a)["bed"]=="ICU-01"
        print("PASS | Doctor notes, patient isolation, roles, retries, amendments and simulation summaries")
        def view28(p):
            reply=client.get("/hospital/assessments/"+str(p))
            assert reply.status_code==200,reply.text
            return reply.json()
        def save28(p,body,status=201,key=None,role="Nurse"):
            r=client.post("/hospital/assessments/"+str(p),json=body,headers={"X-Ward-Key":keys[role]["key"],"Idempotency-Key":str(key or uuid4())})
            assert r.status_code==status,(r.status_code,r.text)
            return r.json()
        assert view28(a)["template"]=="ICU"
        send(b,"admit",15,None,"MEDM-01",201)
        assert "Chronic illnesses" in str(view28(b)["forms"]["Admission"])
        body=dict(author="Test",kind="Admission",day="2026-12-31",shift="Night",version=0,movement=16,template="MEDM",fields={"Chronic illnesses":"Demo"},signed=False,simulation_only=True)
        save28(b,body,403,role="Doctor")
        save28(b,dict(body,simulation_only=False),422)
        save28(b,dict(body,fields={"LMP":"Test"}),422)
        key28=uuid4()
        draft=save28(b,body,key=key28)["id"]
        save28(b,body,200,key28)
        save28(b,body,409)
        signed=save28(b,dict(body,version=1,amends=draft,reason="Complete",signed=True))["id"]
        save28(b,dict(body,version=2,amends=signed,signed=True),422)
        save28(b,dict(body,version=2,amends=signed,signed=True,reason="Correction"))
        assert not view28(a)["entries"]
        send(b,"transfer",16,"MEDM-01","LAB-01",201)
        obs=view28(b)
        assert obs["template"]=="LAB" and "Contraction onset" in str(obs["forms"]) and obs["entries"][0]["bed"]=="MEDM-01"
        save28(b,dict(body,version=3),409)
        save28(b,dict(body,kind="Transfer",template="LAB",movement=17,version=3,fields={"Fetal movements":"Demo"},signed=True))
        save28(b,dict(body,kind="Kardex",template="LAB",movement=17,version=4,fields={"Diet and feeding":"Demo"},signed=True))
        send(b,"discharge",17,"LAB-01",None,201)
        assert len(view28(b)["entries"])==5
        print("PASS | Medical and Labour assessment separation, drafts, signing, amendments, transfer, Kardex and history")
        from app.routers.ward_admissions import shift29
        from datetime import datetime as Moment
        for clock,expected in [("06:59",("2026-12-30","Night")),("07:00",("2026-12-31","Morning")),("15:00",("2026-12-31","Afternoon")),("23:00",("2026-12-31","Night"))]:
            dt,sh=shift29(Moment.fromisoformat("2026-12-31T"+clock+"+03:00"))
            assert (str(dt),sh)==expected
        send(b,"admit",18,None,"MEDM-01",201)
        with engine.connect() as cx:
            observed=cx.exec_driver_sql("select clock_timestamp()").scalar().astimezone(timezone(timedelta(hours=3))).replace(microsecond=0)
        dt,sh=shift29(observed)
        fields29={"Observed EAT":observed.isoformat()[:19],"Source":"Synthetic","Volume (mL)":"0","Include in balance":"Yes"}
        item=dict(body,movement=19,version=5,kind="Fluid intake",fields=fields29,signed=True,day=str(dt),shift=sh)
        assert len(view28(b)["charts"])==13
        assert view28(b)["specialty"]["name"]=="Medical" and "Medical review" in view28(b)["charts"]
        from app.routers.ward_admissions import select37
        day37=date(2026,12,31)
        assert select37("GEN",day37,day37)=="Newborn"
        assert select37("GEN",date(2026,12,3),day37)=="Paediatric"
        assert select37("LAB",None,day37)=="Labour"
        assert select37("PN",None,day37)=="Postnatal"
        assert select37("NBU",None,day37)=="Newborn"
        save28(b,dict(item,day="2000-01-01"),422)
        for bad in ("-3","NaN","1.111",""):
            save28(b,dict(item,fields={**fields29,"Volume (mL)":bad}),422)
        save28(b,item,403,role="Doctor")
        save28(a,item,409)
        key=uuid4()
        result=save28(b,item,key=key)
        save28(b,item,200,key)
        save28(b,dict(item,version=6,reason="Correction",amends=result["id"],fields={**fields29,"Volume (mL)":"3.25"}))
        assert view28(b)["entries"][1]["fields"]["Volume (mL)"]=="0"
        pain=dict(item,kind="Pain observation",version=7,fields={"Observed EAT":observed.isoformat()[:19],"Pain score":"11"})
        save28(b,pain,422)
        pain["fields"]["Pain score"]="0"
        save28(b,pain)
        def monitor36(person):
            result=client.get(f"/hospital/monitor/{person}")
            assert result.status_code==200,result.text
            data=result.json()
            assert data["patient_id"]==str(person) and data["simulation_only"]
            return data
        assert any(p["key"]=="pain" and p["value"]=="0" for p in monitor36(b)["points"])
        assert not any(p["key"]=="pain" for p in monitor36(a)["points"])
        assert client.get(f"/hospital/monitor/{uuid4()}").status_code==404
        spec=dict(item,version=8,kind="Medical review",fields={"Observed EAT":observed.isoformat()[:19],"Current concerns":"Simulation"})
        save28(b,dict(spec,kind="Newborn review"),422)
        save28(b,dict(spec,fields={"Observed EAT":observed.isoformat()[:19]}),422)
        save28(b,spec)
        print("PASS | Specialty selection, signed observation and unit isolation")
        plan=dict(item,version=9,kind="Care plan",fields={"Nursing diagnosis":"Demo","Goals":"Demo","Interventions":"Demo","Plan status":"Active","Priority":"Medium"})
        save28(b,dict(plan,fields={"Goals":"Incomplete"}),422)
        save28(b,dict(plan,fields={**plan["fields"],"Priority":"Invalid"}),422)
        save28(b,plan)
        from app.routers.ward_admissions import sections
        assert "Neurological examination" in sections["Consultation"]
        assert "Nutrition goals" in str(view28(b)["forms"])
        print("PASS | Care plan signing, nutrition and clerking")
        send(b,"discharge",19,"MEDM-01",None,201)
        print("PASS | Chart catalogue, EAT boundaries, volumes, authors, isolation, retry and correction")
        def dxorder(dept,test="Training"):
            chart=record(a)
            return write(a,dict(base,version=chart["version"],dispatch=True,kind="Investigation request",fields={"Type":dept,"Investigation":test,"Indication":"Demo"}))["id"]
        def dxstep(oid,v,action,role,status=201,patient=a,key=None,**extras):
            data=dict(patient_id=str(patient),version=v,action=action,author=role,detail="Test "+action,simulation_only=True)
            data.update(extras)
            r=client.post("/hospital/investigations/"+oid,json=data,headers={"Idempotency-Key":str(key or uuid4()),"X-Ward-Key":keys[role]["key"]})
            assert r.status_code==status,(r.status_code,r.text)
        assert record(a)["investigations"]==[]
        lab=dxorder("Laboratory")
        image=dxorder("Imaging")
        assert len(client.get("/hospital/investigations?department=Imaging").json()["items"])==1
        dxstep(lab,1,"Received","Laboratory",409)
        dxstep(lab,1,"Collected","Doctor",403,specimen="S1")
        dxstep(lab,1,"Collected","Nurse",404,patient=b,specimen="S1")
        token=uuid4()
        dxstep(lab,1,"Collected","Nurse",key=token,specimen="S1")
        dxstep(lab,1,"Collected","Nurse",200,key=token,specimen="S1")
        dxstep(lab,2,"Received","Laboratory")
        param=dict(name="Demo parameter",unit="test",value="0",low="0",high="12")
        dxstep(lab,3,"Report","Laboratory",422,structured=dict(parameters=[dict(param,low="15")]))
        dxstep(lab,3,"Report","Laboratory",422,structured=dict(parameters=[param,param]))
        dxstep(lab,3,"Report","Laboratory",structured=dict(parameters=[dict(param,name="Returned value")]))
        assert "Returned value" not in str(record(a)["investigations"])
        assert "Test Report" not in str(record(a)["investigations"])
        dxstep(lab,4,"Verified","Laboratory",403)
        dxstep(lab,4,"Returned","LaboratoryVerifier")
        event=uuid4()
        dxstep(lab,5,"Report","Laboratory",key=event,structured=dict(parameters=[param]))
        dxstep(lab,5,"Report","Laboratory",200,key=event,structured=dict(parameters=[param]))
        dxstep(lab,5,"Report","Laboratory",409,key=event,structured=dict(parameters=[dict(param,value="10")]))
        dxstep(lab,6,"Verified","LaboratoryVerifier",409,author="Laboratory")
        dxstep(lab,6,"Verified","LaboratoryVerifier")
        dxstep(lab,7,"Verified","LaboratoryVerifier",409)
        dxstep(image,1,"Performed","Radiology")
        import base64,io
        from PIL import Image
        picture=io.BytesIO()
        Image.new("RGB",(16,16)).save(picture,"PNG")
        scan=dict(findings="Synthetic image",impression="Demo",image=base64.b64encode(picture.getvalue()).decode())
        dxstep(image,2,"Report","Radiology",422,structured=dict(scan,image="bad"))
        dxstep(image,2,"Report","Radiology",structured=scan)
        assert "Synthetic image" not in str(record(a)["investigations"])
        dxstep(image,3,"Verified","RadiologyVerifier")
        final=record(a)["investigations"]
        assert "Returned value" not in str(final) and "Demo parameter" in str(final)
        assert "Demo parameter" in str(view28(a)["investigations"])
        attach=next(e["id"] for o in final for e in o["events"] if e.get("attachment"))
        assert client.get(f"/hospital/diagnostic-image/{a}/{attach}").content.startswith(bytes([137,80,78,71]))
        assert client.get(f"/hospital/diagnostic-image/{b}/{attach}").status_code==404
        assert len(client.get(f"/hospital/verified-updates/{a}").json()["items"])==2
        assert not client.get(f"/hospital/verified-updates/{b}").json()["items"]
        event33=next(i for i in client.get(f"/hospital/verified-updates/{a}").json()["items"] if i["test"]=="Training")["id"]
        def receipt33(person,role,credential,status,eid=event33):
            rr=client.post(f"/hospital/result-receipts/{person}/{eid}/{role}",headers={"X-Ward-Key":keys[credential]["key"]})
            assert rr.status_code==status,rr.text
            return rr.json()
        receipt33(a,"Doctor","Nurse",403)
        receipt33(b,"Doctor","Doctor",404)
        receipt33(a,"Doctor","Doctor",404,event)
        assert receipt33(a,"Doctor","Doctor",200)==receipt33(a,"Doctor","Doctor",200)
        receipt33(a,"Nurse","Nurse",200)
        assert any(set(i["receipts"])=={"Doctor","Nurse"} for i in client.get(f"/hospital/verified-updates/{a}").json()["items"])
        print("PASS | Independent receipts, ownership, unreleased event rejection and retry")
        print("PASS | Report integrity, references, released values, attachments and notifications")
        other=dxorder("Laboratory")
        dxstep(other,1,"Collected","Nurse",409,specimen="S1")
        dxstep(other,1,"Cancelled","Doctor")
        assert record(b)["investigations"]==[]
        assert sum(x["state"]=="Verified" for x in view28(a)["investigations"])==2
        for index,test in enumerate(["Full blood count","Training panel"]):
            job=dxorder("Laboratory",test)
            dxstep(job,1,"Collected","Nurse",specimen="S33-"+str(index))
            dxstep(job,2,"Received","Laboratory")
            if not index:
                dxstep(job,3,"Report","Laboratory",422,structured=dict(parameters=[dict(param,name="Platelets",unit="mg/dL")]))
                dxstep(job,3,"Report","Laboratory",structured=dict(parameters=[dict(param,name="Platelets",unit="10^9/L")]))
            else:
                q33=client.get("/hospital/investigations?department=Laboratory").json()["items"]
                limits=next(i for i in q33 if i["id"]==job)["rules"]["Demo index"]
                data33=dict(parameters=[dict(name="Demo index",unit="demo",value=limits["bottom"],low=limits["low"],high=limits["high"])])
                key33=uuid4()
                dxstep(job,3,"Report","Laboratory",key=key33,structured=data33)
                dxstep(job,3,"Report","Laboratory",200,key=key33,structured=data33)
                dxstep(job,4,"Verified","LaboratoryVerifier")
                assert any(i["critical"] for i in client.get(f"/hospital/verified-updates/{a}").json()["items"])
        print("PASS | FBC units, automatic demo limits, critical boundary and retry")
        assert not monitor36(b)["meds"] and not monitor36(b)["tasks"]
        assert any(x["group"]=="Investigation" for x in monitor36(a)["events"])
        print("PASS | Patient monitoring, pain boundaries, zero, isolation and discharge")
        print("PASS | Diagnostics routing, specimens, verification, patient isolation and Kardex")
        print("PASS | Nursing history, shifts, SBAR, retries, transfer, task ownership and readmission")
        def submit42(pid,kind,fields,status=201,prev=None,role="Doctor"):
            snap=record(pid)
            payload=dict(base,author="Demo",simulation_only=True,kind=kind,fields=fields,movement=snap["movement"],version=snap["version"],amends=prev,reason="Demo" if prev else None)
            payload={k:payload[k] for k in ("author","simulation_only","kind","fields","movement","version","amends","reason")}
            return write(pid,payload,status,role=role).get("id")
        ref={"Status":"Requested","Specialty":"Demo","Clinical question":"Review","Requested priority":"Routine"}
        rid=submit42(a,"Specialist referral",ref)
        ref["Status"]="Accepted"
        submit42(b,"Specialist referral",ref,409,rid)
        submit42(a,"Specialist referral",ref,403,rid,"Nurse")
        submit42(a,"Specialist referral",ref,201,rid)
        submit42(a,"Specialist referral",ref,409,rid)
        submit42(a,"Ward round",{"Team and disciplines":"Nurse and doctor","Findings":"Demo","Actions":"Review","Responsible person":"Demo","Status":"Planned"})
        apt={"Clinic":"Test","Provider":"Demo","Appointment EAT":"2099-12-01T10:00","Reason for visit":"Test","Status":"Booked"}
        aid=submit42(b,"Outpatient appointment",apt,role="Administrator")
        submit42(a,"Outpatient appointment",apt,409)
        submit42(b,"Outpatient appointment",dict(apt,Status="Cancelled"),201,aid)
        submit42(a,"Outpatient appointment",apt)
        tri={"Status":"Waiting","Assigned category":"Demo","Presentation":"Example","Assessment":"Training"}
        submit42(a,"Emergency triage",tri,409,role="Nurse")
        send(b,"admit",record(b)["movement"],None,"ED-01",201)
        tid=submit42(b,"Emergency triage",tri,role="Nurse")
        submit42(b,"Emergency triage",tri,409,role="Nurse")
        submit42(b,"Emergency triage",dict(tri,Status="Reassessed"),201,tid,"Nurse")
        assert len(client.get("/hospital/coordination").json()["items"])==4
        print("PASS | Rounds, referrals, role checks, duplicate slots, triage and queues")
        case={"Procedure":"Demo","Site":"Synthetic","Surgeon":"Team A","Theatre":"Room 1","Start EAT":"2099-03-01T10:00","End EAT":"2099-03-01T11:00","Status":"Scheduled"}
        def theatre46(**kw):return submit42(a,"Theatre case",case,**kw)
        t=theatre46()
        submit42(b,"Theatre case",dict(case,Surgeon="Other"),409)
        submit42(b,"Theatre case",dict(case,Theatre="Room 2"),409)
        submit42(b,"Theatre case",{**case,"Start EAT":"2099-03-01T12:00"},422)
        case.update(Status="Reviewed")
        theatre46(status=422,prev=t)
        for state46,field46 in [("Reviewed","Preoperative review"),("In theatre","Anaesthesia record"),("Recovery","Operative findings"),("Closed","Outcome")]:
            case.update(Status=state46)
            case[field46]="Demo"
            if state46=="Recovery":case["Recovery handover"]="Demo"
            t=theatre46(prev=t)
        submit42(b,"Theatre case",dict(case,Status="Scheduled"))
        bank={"Product":"Demo","Request reason":"Test","Priority":"Demo","Status":"Requested"}
        req=submit42(a,"Blood bank",bank)
        other=submit42(b,"Blood bank",bank)
        bank.update({"Status":"Reserved","Unit reference":"SIM-BB-001","Laboratory record":"Demo"})
        req=submit42(a,"Blood bank",bank,prev=req,role="Laboratory")
        submit42(b,"Blood bank",bank,409,other,"Laboratory")
        bank.update({"Status":"Verified","Verification comments":"Demo"})
        submit42(a,"Blood bank",bank,403,req,"Laboratory")
        req=submit42(a,"Blood bank",bank,prev=req,role="LaboratoryVerifier")
        bank.update({"Status":"Issued","Issue log":"Demo"})
        req=submit42(a,"Blood bank",bank,prev=req,role="Laboratory")
        bank.update(Status="Completed",Outcome="Demo")
        submit42(a,"Blood bank",bank,409,req,"Nurse")
        def chart46(patient,status):
            v=view28(patient)
            now46=Moment.now(timezone(timedelta(hours=3)))
            day46,shift46=shift29(now46)
            save28(patient,dict(item,kind="Blood transfusion",version=v["version"],movement=v["movement"],template=v["template"],day=str(day46),shift=shift46,fields={"Product":"Demo","Stage":"Demo","Unit reference":"SIM-BB-001","Observed EAT":now46.isoformat()[:19],"Include in balance":"No"}),status)
        chart46(b,409)
        chart46(a,201)
        chart46(a,409)
        submit42(a,"Blood bank",bank,prev=req,role="Nurse")
        print("PASS | Theatre overlap, perioperative history, unit tracking, role and nursing linkage")
    for table in ("simulation_operations","diagnostic_reports","investigation_events","nurse_assessments","doctor_notes","ward_capacity","ward_beds","ward_dispenses","ward_rx_events","ward_medication_log","ward_nursing","ward_occupancy","ward_movements","ward_bed_events"):
        try:
            with engine.begin() as c:c.exec_driver_sql("DELETE FROM "+table)
        except sa.exc.IntegrityError as e:assert e.orig.sqlstate=="23514"
        else:raise AssertionError("Direct delete allowed")
    print("PASS | Bed reuse, conflict rollback, movement versions, retry, transfer, discharge and history")
