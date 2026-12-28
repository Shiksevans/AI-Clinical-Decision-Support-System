"""WardLight AI historical assessment API."""

from datetime import datetime
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from pydantic import (
    BaseModel,
    ConfigDict,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db

from app.models import (
    AIAssessment as AI,
    ClinicalObservation as Obs,
    Patient,
)


router = APIRouter(
    prefix="/ai",
    tags=["AI history - synthetic only"],
)


# --------------------------------------------------
# Assessment summary schema
# --------------------------------------------------

class Summary(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID

    observation_id: UUID

    model_version: str

    anomaly_score: float

    threshold: float

    flagged: bool

    created_at: datetime

    simulation_only: bool


# --------------------------------------------------
# Detailed assessment schema
# --------------------------------------------------

class Detail(Summary):

    algorithm: str

    input_snapshot: dict

    feature_effects: list[dict]


# --------------------------------------------------
# Retrieve individual assessment
# --------------------------------------------------

@router.get(
    "/assessments/{assessment_id}",
    summary="Retrieve AI assessment details",
)
def assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
) -> Detail:

    """
    Retrieve a stored AI assessment, including
    the original measurements and explanations.
    """

    row = db.get(
        AI,
        assessment_id,
    )

    if row is None:

        raise HTTPException(
            status_code=404,
            detail="Assessment not found",
        )

    return Detail.model_validate(row)


# --------------------------------------------------
# Retrieve patient assessment history
# --------------------------------------------------

@router.get(
    "/patients/{patient_id}/assessments",
    summary="Retrieve patient AI assessment history",
)
def history(
    patient_id: UUID,
    flagged: bool | None = None,
    limit: int = Query(
        20,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        0,
        ge=0,
    ),
    db: Session = Depends(get_db),
) -> list[Summary]:

    """
    Retrieve historical AI assessments.

    Assessments are ordered by creation time,
    with the newest assessment first.

    Optional filtering supports flagged and
    unflagged assessments.
    """

    patient = db.get(
        Patient,
        patient_id,
    )

    if patient is None:

        raise HTTPException(
            status_code=404,
            detail="Patient not found",
        )

    query = (
        select(AI)
        .join(
            Obs,
            AI.observation_id == Obs.id,
        )
        .where(
            Obs.patient_id == patient_id
        )
    )

    if flagged is not None:

        query = query.where(
            AI.flagged == flagged
        )

    query = query.order_by(
        AI.created_at.desc(),
        AI.id.desc(),
    )

    rows = db.scalars(
        query.offset(offset).limit(limit)
    )

    return [
        Summary.model_validate(row)
        for row in rows
    ]