"""Block 15A integration checks. Run only in the installer's isolated cluster."""
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
from uuid import uuid4
import sqlalchemy as sa


def run_neonatal(engine, directory, browser=None):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.models import Patient, PregnancyEpisode, PregnancyFetus
    from app.models.delivery import DeliveryEpisode,BirthOutcome
    from app.models.neonatal import observations
    from app.services.delivery_corrections import correct_delivery_records
    directory=Path(directory).resolve()
    if not directory.parent.name.startswith('wardlight_postpartum_') or engine.url.database!='wardlight_postpartum_test':
        raise RuntimeError('Isolated database required')
    p,e,d=uuid4(),uuid4(),uuid4()
    babies=[uuid4(),uuid4()]
    outcomes=[uuid4(),uuid4()]
    now=datetime.now(timezone.utc)
    birth=now-timedelta(hours=2)
    with engine.begin() as c:
        if Path(c.exec_driver_sql('show data_directory').scalar_one()).resolve()!=directory:
            raise RuntimeError('Unexpected cluster')
        c.execute(Patient.__table__.insert().values(id=p,medical_record_number='MRN-'+uuid4().hex[:16],
            first_name='Synthetic',last_name='Mother',sex='Female',date_of_birth=date(1990,1,1)))
        c.execute(PregnancyEpisode.__table__.insert().values(id=e,patient_id=p,status='active',fetal_count=2,
            last_menstrual_period=now.date()-timedelta(days=280),recorded_by='Synthetic',simulation_only=True))
        for i,f in enumerate(babies):
            c.execute(PregnancyFetus.__table__.insert().values(id=f,pregnancy_id=e,fetus_number=i+1,
                identifier_label='Baby '+('A','B')[i],status='active',recorded_by='Synthetic',simulation_only=True))
        delivery=DeliveryEpisode.__table__
        c.execute(delivery.insert().values(id=d,patient_id=p,pregnancy_id=e,recorded_by='Synthetic',
            idempotency_key=uuid4(),simulation_only=True))
        c.execute(delivery.update().where(delivery.c.id==d).values(status='in_progress',started_at=birth-timedelta(hours=1)))
        for i,f in enumerate(babies):
            c.execute(BirthOutcome.__table__.insert().values(id=outcomes[i],patient_id=p,pregnancy_id=e,
                delivery_id=d,fetus_id=f,birth_order=i+1,birth_at=birth+timedelta(minutes=i),
                outcome_code='live_birth',recorded_by='Synthetic',idempotency_key=uuid4(),simulation_only=True))
        c.execute(delivery.update().where(delivery.c.id==d).values(status='completed',completed_at=birth+timedelta(minutes=5)))
    def expect(r,status):
        if r.status_code!=status:raise AssertionError((status,r.status_code,r.text[:500]))
        return r.json()
    with TestClient(app) as client:
        def post(url,body,key=None):
            return client.post(url,json=body,headers={'Idempotency-Key':str(key or uuid4())})
        urls=[]
        children=[]
        for i,f in enumerate(babies):
            path=f'/patients/{p}/pregnancies/{e}/deliveries/{d}/outcomes/{outcomes[i]}/newborn'
            result=expect(post(path,dict(first_name=('Alice','Beth')[i],last_name='Synthetic',sex='Female',
                linked_by='Synthetic',simulation_only=True,fetus_id=str(f))),201)
            child=result['newborn_patient_id']
            children.append(child)
            urls.append(path+'/'+child+'/observations')
        a,b=urls
        assert children[0]!=children[1]
        key=uuid4()
        panel=dict(recorded_by='Synthetic',observed_at=(birth+timedelta(minutes=10)).isoformat(),
                   simulation_only=True,readings=dict(heart_rate=120,oxygen_saturation=96,feeding_method='Synthetic',neonatal_weight=3000,recumbent_length=49,head_circumference=34,oral_intake=12,urine_output=0))
        assert expect(post(a,panel,key),201)['created']
        assert not expect(post(a,panel,key),200)['created']
        expect(post(a,dict(panel,readings={'heart_rate':110}),key),409)
        expect(post(a.replace(children[0],children[1]),panel),404)
        expect(client.get(b.replace(children[1],children[0])),404)
        assert expect(client.get(b),200)['items']==[]
        print('PASS | Twin isolation, ownership and idempotency')
        for change in [dict(simulation_only=False),dict(observed_at=(birth-timedelta(seconds=1)).isoformat()),
                       dict(observed_at=(now+timedelta(days=1)).isoformat()),dict(observed_at='2020-01-01T00:00:00'),
                       dict(recorded_by=' '),dict(patient_id=str(p))]:
            expect(post(a,dict(panel,**change)),422)
        for readings in [{},{'oxygen_saturation':101},{'heart_rate':True},{'grunting':' '},
                         {'maternal_pulse':88},{'neonatal_weight':-1}]:
            expect(post(a,dict(panel,readings=readings)),422)
        result=expect(client.get(a),200)
        assert len(result['fields'])==19 and len(result['items'])==1
        assert result['items'][0]['readings']['heart_rate']['value']==120
        print('PASS | Validation and history')
        for i in range(10):
            expect(post(a,dict(panel,observed_at=(birth+timedelta(minutes=11+i)).isoformat(),readings={'heart_rate':i,**(dict(neonatal_weight=3150,recumbent_length=50,head_circumference=35,oral_intake=8,stool_output=0,breastfeeding_duration=6) if i==9 else {})})),201)
        first=expect(client.get(a),200)
        second=expect(client.get(a+'?page=2'),200)
        assert first['more'] and len(first['items'])==10 and second['items'][0]['id']==str(key)
        assert first['items'][-1]['readings']['heart_rate']['value']==0
        expect(post(b,dict(panel,readings=dict(neonatal_weight=2700,enteral_intake=9))),201)
        for code in ("oral_intake","enteral_intake","urine_output","stool_output","breastfeeding_duration"):
            for bad in (-1,True,"10"):
                expect(post(a,dict(panel,readings={code:bad})),422)
        assert first["items"][0]["readings"]["neonatal_weight"]["value"]==3150
        assert second["items"][0]["readings"]["urine_output"]["value"]==0
        assert expect(client.get(b),200)["items"][0]["readings"]["enteral_intake"]["value"]==9
        print("PASS | Growth history, feeding, output, invalid inputs and twin separation")
        components=dict(apgar_appearance=0,apgar_pulse=1,apgar_grimace=2,apgar_activity=1,apgar_respiration=2)
        assessment=dict(recorded_by="Synthetic",simulation_only=True,minutes_after_birth=1,components=components)
        apkey=uuid4()
        assert expect(post(a,assessment,apkey),201)["created"]
        assert not expect(post(a,assessment,apkey),200)["created"]
        expect(post(a,assessment),409)
        expect(post(a,dict(assessment,minutes_after_birth=5),apkey),409)
        for bad in [-1,3,False,1.5,"1"]:
            expect(post(a,dict(assessment,components=dict(components,apgar_pulse=bad))),422)
        for change in [dict(components={}),dict(components=dict(components,extra=1)),dict(minutes_after_birth=3),
                       dict(observed_at=panel["observed_at"]),dict(simulation_only=False),dict(recorded_by=" ")]:
            expect(post(a,dict(assessment,**change)),422)
        expect(post(b,assessment),201)
        zero=dict.fromkeys(components,0)
        expect(post(a,dict(assessment,minutes_after_birth=5,components=zero)),201)
        expect(post(b,dict(assessment,minutes_after_birth=5,components=dict.fromkeys(components,2))),201)
        def scores(path):
            items=expect(client.get(path),200)["items"]
            items+=expect(client.get(path+"?page=2"),200)["items"]
            return [r for r in items if "apgar_total" in r]
        left,right=scores(a),scores(b)
        assert [r["apgar_total"] for r in left]==[0,6]
        assert [r["apgar_total"] for r in right]==[10,6]
        assert datetime.fromisoformat(left[1]["observed_at"])==birth+timedelta(minutes=1)
        assert datetime.fromisoformat(right[1]["observed_at"])==birth+timedelta(minutes=2)
        print("PASS | Apgar totals, exact retries, component validation and twin-specific timestamps")

        ca,cb=[u.removesuffix("/observations")+"/care" for u in urls]
        def entry(kind,n,**kw):
            return dict(kind=kind,expected_version=n,simulation_only=True,recorded_by="Fixture",
                        notes="Synthetic care",at_time=(birth+timedelta(minutes=30+n)).isoformat(),**kw)
        admit=entry("admit",0,location="Ward A")
        cid=uuid4()
        expect(post(ca,entry("care",0)),409)
        expect(post(ca,dict(admit,simulation_only=False)),422)
        expect(post(ca,dict(admit,at_time=birth.isoformat()[:-6])),422)
        expect(post(ca,dict(admit,at_time=(birth-timedelta(seconds=1)).isoformat())),422)
        expect(post(ca,admit,cid),201)
        expect(post(ca,admit,cid),200)
        expect(post(ca,dict(admit,notes="Changed"),cid),409)
        expect(post(ca,admit),409)
        expect(post(ca,entry("transfer",1,location="Ward A")),422)
        expect(post(ca,entry("care",1,feeding="Synthetic feed")),201)
        expect(post(ca,entry("transfer",2,location="Ward B")),201)
        expect(post(ca,entry("discharge",3,location="Home",follow_up=birth.isoformat())),422)
        discharge=entry("discharge",3,location="Home",follow_up=(now-timedelta(minutes=15)).isoformat())
        wrong=expect(post(ca,discharge),201)["id"]
        expect(post(ca,entry("care",4)),409)
        expect(post(ca,entry("void",4,target=str(cid))),409)
        expect(post(ca,dict(entry("void",4,target=wrong),notes="Correction fixture")),201)
        current=expect(client.get(ca),200)
        assert current["location"]=="Ward B" and current["status"]=="admitted" and len(current["items"])==5
        expect(post(ca,dict(discharge,expected_version=5,notes="Updated discharge plan")),201)
        assert expect(client.get(cb),200)["version"]==0
        expect(post(cb,entry("admit",0,location="Ward C")),201)
        assert expect(client.get(ca),200)["status"]=="discharged"
        from app.models.neonatal import care_events
        with engine.begin() as conn:
            for stmt in (care_events.delete(),care_events.update().values(notes="Edited")):
                try:
                    with conn.begin_nested():
                        conn.execute(stmt)
                except sa.exc.IntegrityError as exc:
                    assert exc.orig.sqlstate=="23514"
                else:
                    raise AssertionError("Care history changed")
        print("PASS | Admission, transfers, follow-up, corrections, twin isolation and immutable care history")
        maternal=f"/patients/{p}/pregnancies/{e}/deliveries/{d}/postpartum/care"
        expect(client.get(maternal.replace(str(p),str(uuid4()))),404)
        expect(client.get(maternal.replace(str(e),str(uuid4()))),404)
        expect(client.get(maternal.replace(str(d),str(uuid4()))),404)
        states=expect(client.get(maternal),200)
        assert states["version"]==0 and states["children"]==[{"order":1,"status":"discharged"},{"order":2,"status":"admitted"}]
        initial=entry("admit",0,location="Postnatal ward")
        request_id=uuid4()
        expect(post(maternal,dict(initial,at_time=birth.isoformat())),422)
        expect(post(maternal,dict(initial,simulation_only=False)),422)
        expect(post(maternal,entry("discharge",0,location="Home")),409)
        expect(post(maternal,initial,request_id),201)
        expect(post(maternal,initial,request_id),200)
        expect(post(maternal,dict(initial,notes="Conflict"),request_id),409)
        expect(post(maternal,entry("care",0)),409)
        expect(post(maternal,dict(entry("care",1,feeding="Support documented"),notes="Recovery record")),201)
        expect(post(maternal,entry("transfer",2,location="Recovery suite")),201)
        leave=entry("discharge",3,location="Home",follow_up=(now+timedelta(days=3)).isoformat())
        expect(post(maternal,dict(leave,follow_up=birth.isoformat())),422)
        prior=expect(post(maternal,dict(leave,notes="Superseded plan")),201)["id"]
        expect(post(maternal,entry("care",4)),409)
        expect(post(maternal,entry("void",4,target=str(request_id))),409)
        expect(post(maternal,dict(entry("void",4,target=prior),notes="Incorrect plan")),201)
        assert expect(client.get(maternal),200)["location"]=="Recovery suite"
        expect(post(maternal,dict(leave,expected_version=5,notes="Updated maternal plan")),201)
        final=expect(client.get(maternal),200)
        assert final["version"]==6 and final["status"]=="discharged" and final["children"]==states["children"]
        from app.models.neonatal import maternal_events
        with engine.begin() as conn:
            for stmt in [maternal_events.delete(),maternal_events.update().values(notes="Edited")]:
                try:
                    with conn.begin_nested():
                        conn.execute(stmt)
                except sa.exc.IntegrityError as exc:
                    assert exc.orig.sqlstate=="23514"
                else:
                    raise AssertionError("Maternal history changed")
        print("PASS | Maternal ownership, recovery, transfers, family status, retries and corrections")
        follow= maternal.removesuffix("/postpartum/care")+"/followups"
        def board():
            return expect(client.get(follow),200)["people"]
        expect(client.get(follow.replace(str(p),str(uuid4()))),404)
        family=board()
        assert [x["status"] for x in family]==["upcoming","overdue","awaiting"]
        def update(person,action,days=None):
            return dict(subject=person["subject"],discharge_id=person["discharge_id"],version=person["version"],
                        action=action,due=(now+timedelta(days=days)).isoformat() if days else None,
                        recorded_by="Fixture",notes="Review "+person["label"],simulation_only=True)
        visit=update(family[1],"miss")
        expect(post(follow,dict(visit,simulation_only=False)),422)
        expect(post(follow,dict(visit,subject="mother")),404)
        expect(post(follow,dict(visit,discharge_id=wrong)),404)
        expect(post(follow,update(family[0],"miss")),409)
        rid=uuid4()
        expect(post(follow,visit,rid),201)
        expect(post(follow,visit,rid),200)
        expect(post(follow,dict(visit,notes="Conflict"),rid),409)
        expect(post(follow,visit),409)
        assert board()[1]["status"]=="missed"
        expect(post(follow,update(board()[1],"schedule",-1)),422)
        expect(post(follow,update(board()[1],"schedule",4)),201)
        expect(post(follow,update(board()[1],"reschedule",5)),201)
        expect(post(follow,update(board()[1],"cancel")),201)
        assert board()[1]["status"]=="cancelled"
        expect(post(follow,update(board()[1],"schedule",6)),201)
        expect(post(follow,update(board()[1],"complete")),201)
        assert board()[1]["status"]=="completed" and board()[1]["version"]==6
        assert board()[0]==family[0] and board()[2]==family[2]
        from app.models.neonatal import follow_events
        with engine.begin() as conn:
            for stmt in (follow_events.delete(),follow_events.update().values(notes="Edited")):
                try:
                    with conn.begin_nested():
                        conn.execute(stmt)
                except sa.exc.IntegrityError as exc:
                    assert exc.orig.sqlstate=="23514"
                else:
                    raise AssertionError("Follow-up history changed")
        print("PASS | Follow-up dates, attendance, missed visit, rebooking, cancellation, retries and immutable history")
        from app.routers.ward_overview import present
        from types import SimpleNamespace
        sample=SimpleNamespace(episode=e,delivery=d,status="completed",birth_order=1,linked=True,
            kind="discharge",action=None,due=now,started_at=birth,completed_at=birth)
        assert present(sample,now)["visit"]=="Overdue"
        sample.action="complete"
        assert present(sample,now)["visit"]=="Completed"
        p2,e2,d2=uuid4(),uuid4(),uuid4()
        with engine.begin() as c:
            c.execute(Patient.__table__.insert().values(id=p2,medical_record_number='MRN-'+uuid4().hex[:16],
                first_name='Synthetic',last_name='Census',sex='Female',date_of_birth=date(1991,1,1)))
            c.execute(PregnancyEpisode.__table__.insert().values(id=e2,patient_id=p2,status='active',fetal_count=1,
                last_menstrual_period=now.date()-timedelta(days=275),recorded_by='Synthetic',simulation_only=True))
            c.execute(PregnancyFetus.__table__.insert().values(id=uuid4(),pregnancy_id=e2,fetus_number=1,
                identifier_label='Baby A',status='active',recorded_by='Synthetic',simulation_only=True))
            c.execute(delivery.insert().values(id=d2,patient_id=p2,pregnancy_id=e2,recorded_by='Synthetic',
                idempotency_key=uuid4(),simulation_only=True))
            c.execute(delivery.update().where(delivery.c.id==d2).values(status='in_progress',started_at=birth))
        def census():
            response=client.get("/maternity/operations")
            data=expect(response,200)
            assert data["simulation_only"] and response.headers["cache-control"]=="no-store"
            assert not any(v in response.text for v in ("Synthetic","MRN-",str(p),str(e),"Recovery record","recorded_by"))
            return data["rows"]
        records=census()
        assert len(records)==4
        assert sum(r["stage"]=="in_progress" for r in records)==1
        group={r["person"]:r for r in records if r["delivery"]==d.hex[:12].upper()}
        assert group["Mother"]["visit"]=="Upcoming" and group["Baby 1"]["visit"]=="Completed"
        assert group["Baby 2"]["care"]=="In care" and group["Mother"]["care"]=="Discharged"
        print("PASS | Operations snapshot, active labour, separate families, twin statuses and privacy")
        if browser is not None:
            browser(client,p,e,babies,children,outcomes)
        version=expect(client.get(cb),200)["version"]
        expect(post(cb,entry("discharge",version,location="Home") | {"at_time":datetime.now(timezone.utc).isoformat()}),201)
        assert board()[2]["status"]=="unscheduled"
        expect(post(follow,update(board()[2],"schedule",10)),201)
        assert board()[2]["status"]=="upcoming" and board()[1]["status"]=="completed"

        with engine.begin() as c:
            for stmt in [observations.delete(),observations.update().values(recorded_by='Changed')]:
                try:
                    with c.begin_nested():c.execute(stmt)
                except sa.exc.IntegrityError as exc:
                    assert exc.orig.sqlstate=='23514'
                else:raise AssertionError('Immutable operation accepted')
            correct_delivery_records(c,patient_id=p,pregnancy_id=e,delivery_id=d,scope='delivery',
                corrected_by='Simulation reviewer',reason='Neonatal history test')
        expect(post(a,panel),404)
        expect(client.get(b),404)
        expect(client.get(follow),409)
        expect(post(follow,visit),409)
        assert not any(x["delivery"]==d.hex[:12].upper() for x in census())
        archived=expect(client.get(maternal),200)
        assert archived["historical"] and archived["version"]==6 and archived["children"]==[]
        expect(post(maternal,entry("care",6)),409)
        expect(client.get(ca),404)
        expect(post(cb,entry("care",1)),404)
        with engine.connect() as c:
            assert c.scalar(sa.select(sa.func.count()).select_from(observations))==16
        print('PASS | Pagination, zero values, immutable history and corrected link protection')
