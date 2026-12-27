from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db

from app.models import (
    Patient,
    ClinicalObservation,
    NEWS2Assessment,
)

from app.schemas.news2 import (
    NEWS2Response,
    NEWS2HistoryResponse,
    NEWS2TrendResponse,
)

from app.services.news2_assessment import (
    SCORING_VERSION,
    get_assessment_by_observation,
    get_latest_assessment,
    get_assessment_history,
)


router = APIRouter(
    tags=["NEWS2 Risk Assessments"],
)


def verify_patient(
    db: Session,
    patient_id: UUID,
) -> Patient:
    """Verify that the patient exists."""

    patient = db.get(Patient, patient_id)

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found.",
        )

    return patient


# -----------------------------------------
# LATEST NEWS2 ASSESSMENT
# -----------------------------------------

@router.get(
    "/patients/{patient_id}/news2/latest",
    response_model=NEWS2Response,
    summary="Retrieve latest NEWS2 assessment",
)
def latest_news2_assessment(
    patient_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Retrieve the most recently assessed observation.
    Newer unassessed observations may exist.
    """

    verify_patient(db, patient_id)

    assessment = get_latest_assessment(
        db=db,
        patient_id=patient_id,
    )

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="No NEWS2 assessment available.",
        )

    return assessment


# -----------------------------------------
# NEWS2 ASSESSMENT HISTORY
# -----------------------------------------

@router.get(
    "/patients/{patient_id}/news2/history",
    response_model=NEWS2HistoryResponse,
    summary="Retrieve NEWS2 assessment history",
)
def news2_assessment_history(
    patient_id: UUID,
    limit: int = Query(
        default=50,
        ge=1,
        le=500,
    ),
    db: Session = Depends(get_db),
):
    """Retrieve assessments from newest to oldest."""

    verify_patient(db, patient_id)

    assessments = get_assessment_history(
        db=db,
        patient_id=patient_id,
        limit=limit,
    )

    return {
        "patient_id": patient_id,
        "returned_count": len(assessments),
        "assessments": assessments,
    }


# -----------------------------------------
# NEWS2 HISTORICAL TRENDS
# -----------------------------------------

@router.get(
    "/patients/{patient_id}/news2/trends",
    response_model=NEWS2TrendResponse,
    summary="Retrieve NEWS2 score trends",
)
def news2_assessment_trends(
    patient_id: UUID,
    limit: int = Query(
        default=50,
        ge=1,
        le=500,
    ),
    db: Session = Depends(get_db),
):
    """Retrieve chronological assessment graph data."""

    verify_patient(db, patient_id)

    statement = (
        select(
            NEWS2Assessment,
            ClinicalObservation.recorded_at,
        )
        .join(
            ClinicalObservation,
            NEWS2Assessment.observation_id
            == ClinicalObservation.id,
        )
        .where(
            ClinicalObservation.patient_id
            == patient_id,

            NEWS2Assessment.scoring_version
            == SCORING_VERSION,
        )
        .order_by(
            ClinicalObservation.recorded_at.desc(),
            ClinicalObservation.created_at.desc(),
            ClinicalObservation.id.desc(),
        )
        .limit(limit)
    )

    records = db.execute(statement).all()

    trends = []

    for assessment, recorded_at in reversed(records):

        trends.append({
            "observation_id": assessment.observation_id,

            "recorded_at": recorded_at,

            "total_score": assessment.total_score,

            "three_point_fields": (
                assessment.three_point_fields
            ),

            "has_three_point_component": (
                assessment.has_three_point_component
            ),

            "oxygen_scale": assessment.oxygen_scale,

            "scoring_version": (
                assessment.scoring_version
            ),
        })

    return {
        "patient_id": patient_id,
        "returned_count": len(trends),
        "trends": trends,
    }


# -----------------------------------------
# OBSERVATION-SPECIFIC NEWS2 ASSESSMENT
# -----------------------------------------

@router.get(
    "/observations/{observation_id}/news2",
    response_model=NEWS2Response,
    summary="Retrieve NEWS2 assessment by observation",
)
def observation_news2_assessment(
    observation_id: UUID,
    db: Session = Depends(get_db),
):
    """Retrieve an assessment for one observation."""

    observation = db.get(
        ClinicalObservation,
        observation_id,
    )

    if observation is None:
        raise HTTPException(
            status_code=404,
            detail="Observation not found.",
        )

    assessment = get_assessment_by_observation(
        db=db,
        observation_id=observation_id,
    )

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="This observation has no NEWS2 assessment.",
        )

    return assessment