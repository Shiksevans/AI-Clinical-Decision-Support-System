from fastapi import FastAPI

from app.routers import (
    patients,
    patient_management,
    observations,
)


app = FastAPI(
    title="WardLight AI - Clinical Decision Support System",
    version="0.4.0",
    description=(
        "AI-powered clinical decision support "
        "portfolio project. "
        "Patient management, clinical observations "
        "and vital signs monitoring. "
        "Synthetic patient data only. "
        "Not validated for clinical use."
    ),
)


app.include_router(patients.router)
app.include_router(patient_management.router)
app.include_router(observations.router)


@app.get("/", tags=["System"])
def index() -> dict[str, str]:
    return {
        "service": app.title,
        "docs": "/docs",
        "mode": "simulation",
    }


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok"}