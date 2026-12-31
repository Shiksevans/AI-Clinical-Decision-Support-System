"""WardLight AI application entry point."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import (
    patients, patient_management, observations, news2, alerts,
    guidelines, ai, ai_history, dashboard,
)
from app.services.alert_engine import AlertEligibilityError

app = FastAPI(
    title="WardLight AI - Clinical Decision Support System",
    version="0.9.0",
    description=(
        "AI-powered clinical decision support portfolio project. "
        "Patient management, clinical observations, vital signs monitoring, "
        "NEWS2 assessments, explainable clinical alerts, clinical guideline "
        "management, machine learning anomaly detection, feature-level AI "
        "explanations and dashboard statistics. Synthetic data only. "
        "Not validated for clinical use."
    ),
)

app.include_router(patients.router)
app.include_router(patient_management.router)
app.include_router(observations.router)
app.include_router(news2.router)
app.include_router(alerts.router)
app.include_router(guidelines.router)
app.include_router(ai.router)
app.include_router(ai_history.router)
app.include_router(dashboard.router)

from app.routers.ward import router as ward_observation_router
app.include_router(ward_observation_router)

from app.routers.maternity import router as maternity_router
app.include_router(maternity_router)
from app.routers.ward_overview import router as operations_router
app.include_router(operations_router)
from app.routers.ward_admissions import router as admissions_router
app.include_router(admissions_router)


@app.exception_handler(AlertEligibilityError)
async def handle_alert_eligibility(request: Request, error: AlertEligibilityError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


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
