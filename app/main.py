from fastapi import FastAPI

from app.routers import patients


app = FastAPI(
    title="WardLight AI - Clinical Decision Support System",
    version="0.2.0",
    description=(
        "AI-powered clinical decision support portfolio project. "
        "Synthetic patient data only. "
        "Not validated for clinical use."
    ),
)


app.include_router(patients.router)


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