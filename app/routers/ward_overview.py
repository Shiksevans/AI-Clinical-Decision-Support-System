"""Read-only, simulation-only maternity operations snapshot."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database import get_db

router = APIRouter(tags=["Maternity operations"])

# One statement keeps the census, care state and visit status on the same snapshot.
SNAPSHOT = text("""
WITH episodes AS (
    SELECT p.id AS episode,p.patient_id,d.id AS delivery,d.status,d.started_at,d.completed_at
    FROM pregnancy_episodes p
    LEFT JOIN delivery_episodes d ON d.pregnancy_id=p.id AND d.patient_id=p.patient_id
        AND d.simulation_only AND d.status IN ('draft','in_progress','completed')
    WHERE p.simulation_only AND p.status <> 'entered_in_error'
      AND (d.id IS NOT NULL OR p.status='active')
), people AS (
    SELECT episode,delivery,status,started_at,completed_at,
           0 AS birth_order,delivery AS owner_id FROM episodes
    UNION ALL
    SELECT e.episode,e.delivery,e.status,e.started_at,e.completed_at,o.birth_order,l.id
    FROM episodes e JOIN birth_outcomes o ON o.delivery_id=e.delivery
        AND o.pregnancy_id=e.episode AND o.patient_id=e.patient_id
        AND o.simulation_only AND o.record_status='current' AND o.outcome_code='live_birth'
    LEFT JOIN newborn_links l ON l.birth_outcome_id=o.id AND l.maternal_patient_id=e.patient_id
        AND l.simulation_only AND l.record_status='current'
), care AS (
    SELECT false AS baby,delivery_id AS owner_id,id,seq,kind,follow_up,target
    FROM maternal_care WHERE simulation_only
    UNION ALL
    SELECT true,link_id,id,seq,kind,follow_up,target
    FROM neonatal_care WHERE simulation_only
), latest AS (
    SELECT DISTINCT ON (c.baby,c.owner_id) c.*
    FROM care c
    WHERE c.kind <> 'void' AND NOT EXISTS (
        SELECT 1 FROM care v WHERE v.kind='void' AND v.baby=c.baby
          AND v.owner_id=c.owner_id AND v.target=c.id)
    ORDER BY c.baby,c.owner_id,c.seq DESC
), visits AS (
    SELECT DISTINCT ON ((newborn_id IS NOT NULL),COALESCE(maternal_id,newborn_id))
        newborn_id IS NOT NULL AS baby,COALESCE(maternal_id,newborn_id) AS source_id,action,due
    FROM family_followups WHERE simulation_only
    ORDER BY (newborn_id IS NOT NULL),COALESCE(maternal_id,newborn_id),seq DESC
)
SELECT p.episode,p.delivery,p.status,p.started_at,p.completed_at,p.birth_order,
       p.owner_id IS NOT NULL AS linked,c.kind,v.action,
       CASE WHEN c.kind='discharge' THEN COALESCE(v.due,c.follow_up) END AS due
FROM people p LEFT JOIN latest c ON c.baby=(p.birth_order>0) AND c.owner_id=p.owner_id
LEFT JOIN visits v ON v.baby=c.baby AND v.source_id=c.id AND c.kind='discharge'
ORDER BY p.episode,p.delivery,p.birth_order
""")


def present(row, now):
    baby = row.birth_order > 0
    stage = row.status or "pregnancy"
    if baby and not row.linked:
        care = "Registration pending"
    elif row.kind == "discharge":
        care = "Discharged"
    elif row.kind:
        care = "In care"
    elif stage == "completed":
        care = "No admission"
    else:
        care = "—"
    visit = {"complete":"Completed","cancel":"Cancelled","miss":"Missed"}.get(row.action)
    if not visit:
        if row.due:
            visit = "Overdue" if row.due <= now else "Upcoming"
        else:
            visit = "Unscheduled" if care == "Discharged" else "—"
    return dict(reference=row.episode.hex[:12].upper(),
                delivery=row.delivery.hex[:12].upper() if row.delivery else None,
                person=f"Baby {row.birth_order}" if baby else "Mother",
                stage=stage,care=care,visit=visit,due=row.due,
                started=row.started_at,completed=row.completed_at)


@router.get("/maternity/operations")
def operations(response:Response, db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    now=datetime.now(timezone.utc)
    rows=[present(x,now) for x in db.execute(SNAPSHOT)]
    return dict(as_of=now,simulation_only=True,rows=rows)
