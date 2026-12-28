from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import (
    patients,
    patient_management,
    observations,
    news2,
    alerts,
    guidelines,
)

from app.services.alert_engine import (
    AlertEligibilityError,
)


app = FastAPI(
    title="WardLight AI - Clinical Decision Support System",
    version="0.8.0",
    description=(
        "Clinical decision support portfolio project. "
        "Patient management, clinical observations, "
        "vital signs monitoring, NEWS2 assessments, "
        "explainable alerts and clinical guidelines. "
        "Synthetic data only. "
        "Not validated for clinical use."
    ),
)


app.include_router(patients.router)

app.include_router(patient_management.router)

app.include_router(observations.router)

app.include_router(news2.router)

app.include_router(alerts.router)

app.include_router(guidelines.router)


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


@app.get("/", tags=["System"])
def index() -> dict[str, str]:

    return {
        "service": app.title,
        "version": app.version,
        "docs": "/docs",
        "mode": "simulation",
    }


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:

    return {"status": "ok"}