"""Persist one synthetic assessment per observation and model version."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.dataset import FEATURES
from app.ml.explain import explain
from app.models import AIAssessment, ClinicalObservation


def assess_observation(db: Session, observation_id: UUID, bundle: dict,
                       reference: dict) -> AIAssessment | None:
    """Caller owns the transaction. Flush new observations before calling."""
    observation = db.scalar(
        select(ClinicalObservation)
        .where(ClinicalObservation.id == observation_id)
        .with_for_update()
    )
    if observation is None:
        return None

    existing = db.scalar(select(AIAssessment).where(
        AIAssessment.observation_id == observation_id,
        AIAssessment.model_version == bundle["version"],
    ))
    if existing is not None:
        return existing

    snapshot = {key: getattr(observation, key) for key in FEATURES}
    snapshot["temperature_c"] = float(snapshot["temperature_c"])
    result = explain(bundle, snapshot, reference)
    record = AIAssessment(
        observation_id=observation_id,
        model_version=result["version"],
        algorithm="IsolationForest",
        anomaly_score=result["score"],
        threshold=result["threshold"],
        feature_effects=result["effects"],
        input_snapshot=snapshot,
        simulation_only=True,
    )
    db.add(record)
    db.flush()
    db.refresh(record)
    return record
