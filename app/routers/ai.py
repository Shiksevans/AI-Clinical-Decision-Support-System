"""WardLight AI synthetic machine learning inference API."""

from decimal import Decimal
from functools import lru_cache
from math import isfinite
from typing import Annotated

import joblib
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

        # Load the trusted local calibrated model.
        bundle = joblib.load(
            DATA / "isolation_v1_1.joblib"
        )

        # Load synthetic reference observations.
        df = pd.read_csv(
            DATA / "wardlight_synthetic_v1.csv"
        )

        train = df.loc[
            df["split"] == "train"
        ]

        # Validate the training partition.
        if (
            len(train) != 8000
            or not train["injected_shift"].eq(0).all()
        ):

            raise ValueError(
                "Unexpected training partition"
            )

        # Calculate reference medians using training data.
        reference = train[
            FEATURES
        ].median().to_dict()

        # Validate model metadata.
        if (
            bundle["version"] != "1.1.0"
            or not isfinite(bundle["threshold"])
        ):

            raise ValueError(
                "Unexpected model metadata"
            )

        # Verify model compatibility and inference.
        explain(
            bundle,
            reference,
            reference,
        )

        return bundle, reference

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail=(
                "AI unavailable. "
                "Check local model and dataset."
            ),
        ) from exc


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