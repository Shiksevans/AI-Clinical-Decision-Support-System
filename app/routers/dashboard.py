"""Read-only, simulation-only dashboard. No inference on summary or activity reads."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AIAssessment as AI, ClinicalAlert as Alert, ClinicalGuideline,
    ClinicalObservation as Obs, NEWS2Assessment as News, Patient,
)
from app.routers import ai

router = APIRouter(prefix="/dashboard", tags=["Dashboard - synthetic only"])


class Patients(BaseModel):
    total: int
    active: int
    inactive: int


class Alerts(BaseModel):
    total: int
    by_status: dict[str, int]
    open_by_severity: dict[str, int]


class Summary(BaseModel):
    simulation_only: bool = True
    generated_at: datetime
    patients: Patients
    observations_total: int
    observations_last_24h: int
    alerts: Alerts
    news2_by_score: dict[str, int]
    ai_total: int
    ai_flagged: int
    ai_unflagged: int
    guideline_records: int


class Activity(BaseModel):
    observation_id: UUID
    patient_id: UUID
    recorded_at: datetime
    alert_count: int
    news2_count: int
    ai_count: int
    latest_ai_flagged: bool | None


def counts(db, field, *filters):
    query = select(field, func.count()).where(*filters).group_by(field)
    return {str(getattr(key, "value", key)): n for key, n in db.execute(query)}


@router.get("/summary")
def summary(db: Session = Depends(get_db)) -> Summary:
    """All-time record counts across versions. Only the 24-hour field is time limited."""
    now = datetime.now(timezone.utc)
    total, active = db.execute(select(
        func.count(Patient.id), func.count().filter(Patient.is_active.is_(True))
    )).one()
    observations, recent = db.execute(select(
        func.count(Obs.id),
        func.count().filter(Obs.recorded_at.between(now - timedelta(hours=24), now)),
    )).one()
    ai_total, flagged = db.execute(select(
        func.count(AI.id), func.count().filter(AI.flagged.is_(True))
    )).one()
    statuses = counts(db, Alert.status)
    # Aggregate saved components without re-running clinical scoring.
    score = (News.heart_rate_score + News.respiratory_rate_score
             + News.oxygen_saturation_score + News.supplemental_oxygen_score
             + News.systolic_bp_score + News.temperature_score + News.consciousness_score)
    return Summary(
        generated_at=now,
        patients=Patients(total=total, active=active, inactive=total-active),
        observations_total=observations, observations_last_24h=recent,
        alerts=Alerts(total=sum(statuses.values()), by_status=statuses,
                      open_by_severity=counts(db, Alert.severity, Alert.status == "OPEN")),
        news2_by_score=counts(db, score),
        ai_total=ai_total, ai_flagged=flagged, ai_unflagged=ai_total-flagged,
        guideline_records=db.scalar(select(func.count()).select_from(ClinicalGuideline)),
    )


@router.get("/activity")
def activity(limit: int = Query(10, ge=1, le=50),
             db: Session = Depends(get_db)) -> list[Activity]:
    """Latest recorded observations with linked record counts. Null means no AI result."""
    def linked(model):
        return select(func.count()).select_from(model).where(
            model.observation_id == Obs.id
        ).correlate(Obs).scalar_subquery()

    latest = select(AI.flagged).where(AI.observation_id == Obs.id).order_by(
        AI.created_at.desc(), AI.id.desc()
    ).limit(1).correlate(Obs).scalar_subquery()
    query = select(
        Obs.id.label("observation_id"), Obs.patient_id, Obs.recorded_at,
        linked(Alert).label("alert_count"), linked(News).label("news2_count"),
        linked(AI).label("ai_count"), latest.label("latest_ai_flagged"),
    ).order_by(Obs.recorded_at.desc(), Obs.created_at.desc(), Obs.id.desc()).limit(limit)
    return [Activity(**row) for row in db.execute(query).mappings()]


@router.get("/status")
def status(db: Session = Depends(get_db)) -> dict:
    """Independent dependency checks. AI checks the cached inference resources."""
    try:
        db.execute(text("SELECT 1"))
        database = "available"
    except SQLAlchemyError:
        database = "unavailable"
    try:
        ai.resources()
        model = "available"
    except HTTPException as error:
        if error.status_code != 503:
            raise
        model = "unavailable"
    return {"database": database, "ai": model, "simulation_only": True}
