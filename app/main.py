from app.routers import ai_history
"""WardLight AI application entry point."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import (
    patients,
    patient_management,
    observations,
    news2,
    alerts,
    guidelines,
    ai,
)

from app.services.alert_engine import (
    AlertEligibilityError,
)


# --------------------------------------------------
# Application configuration
# --------------------------------------------------

app = FastAPI(
    title="WardLight AI - Clinical Decision Support System",
    version="0.9.0",
    description=(
        "AI-powered clinical decision support "
        "portfolio project. "
        "Patient management, clinical observations, "
        "vital signs monitoring, NEWS2 assessments, "
        "explainable clinical alerts, "
        "clinical guideline management, "
        "machine learning anomaly detection "
        "and feature-level AI explanations. "
        "Synthetic data only. "
        "Not validated for clinical use."
    ),
)


# --------------------------------------------------
# Patient management
# --------------------------------------------------

app.include_router(
    patients.router
)

app.include_router(
    patient_management.router
)


# --------------------------------------------------
# Clinical observations
# --------------------------------------------------

app.include_router(
    observations.router
)


# --------------------------------------------------
# Clinical risk assessments
# --------------------------------------------------

app.include_router(
    news2.router
)


# --------------------------------------------------
# Clinical alerts
# --------------------------------------------------

app.include_router(
    alerts.router
)


# --------------------------------------------------
# Clinical reference library
# --------------------------------------------------

app.include_router(
    guidelines.router
)


# --------------------------------------------------
# Artificial intelligence
# --------------------------------------------------

app.include_router(
    ai.router
)


# --------------------------------------------------
# Exception handling
# --------------------------------------------------

@app.exception_handler(AlertEligibilityError)
async def handle_alert_eligibility(
    request: Request,
    error: AlertEligibilityError,
):

    return JSONResponse(
        status_code=422,
        content={
            "detail": str(error)
        },
    )


# --------------------------------------------------
# System endpoints
# --------------------------------------------------

@app.get(
    "/",
    tags=["System"],
)
def index() -> dict[str, str]:

    return {
        "service": app.title,
        "version": app.version,
        "docs": "/docs",
        "mode": "simulation",
    }


@app.get(
    "/health",
    tags=["System"],
)
def health() -> dict[str, str]:

    return {
        "status": "ok"
    }

app.include_router(ai_history.router)
