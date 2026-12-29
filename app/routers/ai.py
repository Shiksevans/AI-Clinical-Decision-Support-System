"""WardLight AI synthetic machine learning inference API."""

from decimal import Decimal
from functools import lru_cache
from uuid import UUID
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.runtime import load_resources, ModelUnavailable
from app.services.ai_assessment import (
    assess_observation,
    preflight_ai,
)
import pandas as pd

from fastapi import APIRouter, HTTPException

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.ml.dataset import FEATURES
from app.ml.explain import explain
from app.ml.train import DATA


router = APIRouter(
    prefix="/ai",
    tags=["AI - synthetic only"],
)


# --------------------------------------------------
# Input validation
# --------------------------------------------------

Count = Annotated[
    int,
    Field(
        strict=True,
        ge=0,
        le=2147483647,
    ),
]


class Reading(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    heart_rate: Count

    respiratory_rate: Count

    oxygen_saturation: int = Field(strict=True, ge=0, le=100)

    systolic_bp: Count

    diastolic_bp: Count

    temperature_c: Decimal = Field(
        gt=0,
        lt=100,
        max_digits=4,
        decimal_places=1,
    )

    @model_validator(mode="after")
    def pressure(self):

        if self.systolic_bp < self.diastolic_bp:

            raise ValueError(
                "Systolic pressure must be at least "
                "diastolic pressure"
            )

        return self


# --------------------------------------------------
# Response schemas
# --------------------------------------------------

class Prediction(BaseModel):

    version: str

    score: float

    threshold: float

    flagged: bool

    simulation_only: bool = True


class Effect(BaseModel):

    feature: str

    observed: float

    reference: float

    score_drop: float


class Explanation(Prediction):

    effects: list[Effect]


# --------------------------------------------------
# Machine learning resource loader
# --------------------------------------------------

@lru_cache(maxsize=1)
def resources():
    try:
        return load_resources(DATA)
    except ModelUnavailable as exc:
        raise HTTPException(503, "AI unavailable. Check local model and dataset.") from exc


# --------------------------------------------------
# Endpoint 1: AI health check
# --------------------------------------------------

@router.get(
    "/health",
    summary="Check AI model availability",
)
def health():

    """Verify that the model and dataset are available."""

    resources()

    return {
        "status": "ok",
        "simulation_only": True,
    }


# --------------------------------------------------
# Endpoint 2: Model information
# --------------------------------------------------

@router.get(
    "/model-info",
    summary="Retrieve AI model information",
)
def model_info():

    """Return machine learning model metadata."""

    bundle, _ = resources()

    return {
        "version": bundle["version"],
        "features": list(FEATURES),
        "threshold": bundle["threshold"],
        "algorithm": "IsolationForest",
        "simulation_only": True,
    }


# --------------------------------------------------
# Endpoint 3: AI anomaly prediction
# --------------------------------------------------

@router.post(
    "/predict",
    summary="Evaluate a synthetic observation",
)
def predict(
    reading: Reading,
) -> Prediction:

    """
    Calculate an anomaly score using the calibrated
    Isolation Forest model.

    The score is not a disease probability.
    """

    bundle, _ = resources()

    x = pd.DataFrame(
        [reading.model_dump()],
        columns=FEATURES,
        dtype=float,
    )

    score = float(
        -bundle["model"].score_samples(x)[0]
    )

    return Prediction(
        version=bundle["version"],
        score=score,
        threshold=bundle["threshold"],
        flagged=score > bundle["threshold"],
    )


# --------------------------------------------------
# Endpoint 4: Explainable AI
# --------------------------------------------------

@router.post(
    "/explain",
    summary="Explain an AI anomaly score",
)
def explanation(
    reading: Reading,
) -> Explanation:

    """
    Calculate an anomaly score and rank the effects
    of individual feature replacements.

    Feature effects describe model sensitivity.
    They do not establish clinical causes.
    """

    bundle, reference = resources()

    result = explain(
        bundle,
        reading.model_dump(),
        reference,
    )

    return Explanation(
        **result
    )


class SavedAssessment(Explanation):
    id: UUID
    observation_id: UUID


@router.post("/observations/{observation_id}/assessment",
             summary="Save or retrieve a synthetic observation assessment")
def save_assessment(observation_id: UUID, db: Session = Depends(get_db)) -> SavedAssessment:
    """Explicit simulation request. Repeated calls return the same version."""
    try:

        preflight_ai(
            db,
            observation_id,
        )

        bundle, reference = resources()

        row = assess_observation(db, observation_id, bundle, reference)
        if row is None:
            raise HTTPException(404, "Observation not found")
        response = SavedAssessment(
            id=row.id, observation_id=row.observation_id, version=row.model_version,
            score=row.anomaly_score, threshold=row.threshold, flagged=row.flagged,
            effects=row.feature_effects, simulation_only=row.simulation_only,
        )
        db.commit()
        return response
    except Exception:
        db.rollback()
        raise
