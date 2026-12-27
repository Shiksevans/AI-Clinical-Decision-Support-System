"""Clinical decision support portfolio project. Synthetic data only."""
from fastapi import FastAPI

app = FastAPI(
    title="Clinical Decision Support System",
    version="0.1.0",
    description="Educational simulation only. Never enter real patient information.",
)


@app.get("/", tags=["System"])
def index() -> dict[str, str]:
    return {"service": app.title, "docs": "/docs", "mode": "simulation"}


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    """Check whether the API process is responding."""
    return {"status": "ok"}
