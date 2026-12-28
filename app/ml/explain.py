"""WardLight AI feature-level anomaly explanations."""

import json

import joblib
import numpy as np
import pandas as pd

from app.ml.dataset import FEATURES
from app.ml.train import DATA


def explain(bundle, reading, reference):
    """Explain score sensitivity using feature replacement."""

    model = bundle["model"]

    # Validate model feature compatibility.
    if (
        list(bundle["features"]) != list(FEATURES)
        or list(model.feature_names_in_) != list(FEATURES)
    ):
        raise ValueError(
            "Feature order mismatch"
        )

    # Validate observation and reference measurements.
    for row in (reading, reference):

        if set(row) != set(FEATURES):
            raise ValueError(
                "Expected exactly six features"
            )

    # Convert measurements to a numeric dataframe.
    x = pd.DataFrame(
        [reading, reference],
        columns=FEATURES,
        dtype=float,
    )

    if not np.isfinite(x.to_numpy()).all():
        raise ValueError(
            "Invalid measurement"
        )

    # Create the original observation and six variants.
    batch = x.iloc[
        [0] * (len(FEATURES) + 1)
    ].reset_index(drop=True)

    # Replace one feature at a time.
    for i in range(len(FEATURES)):

        batch.iat[i + 1, i] = x.iat[1, i]

    # Calculate all anomaly scores together.
    scores = -model.score_samples(batch)

    score = float(scores[0])

    threshold = float(
        bundle["threshold"]
    )

    effects = []

    # Calculate individual feature effects.
    for i, name in enumerate(FEATURES):

        effects.append(
            {
                "feature": name,
                "observed": float(
                    x.iat[0, i]
                ),
                "reference": float(
                    x.iat[1, i]
                ),
                "score_drop": (
                    score - float(scores[i + 1])
                ),
            }
        )

    # Rank features by absolute score change.
    return {
        "version": bundle["version"],
        "score": score,
        "threshold": threshold,
        "flagged": score > threshold,
        "effects": sorted(
            effects,
            key=lambda e: abs(e["score_drop"]),
            reverse=True,
        ),
    }


if __name__ == "__main__":

    print("=" * 60)
    print("WARDLIGHT AI")
    print("Explainable AI Engine")
    print("=" * 60)

    # Load the calibrated model.
    bundle = joblib.load(
        DATA / "isolation_v1_1.joblib"
    )

    # Load the synthetic dataset.
    df = pd.read_csv(
        DATA / "wardlight_synthetic_v1.csv"
    )

    # Calculate reference values from training data only.
    reference = df.loc[
        df["split"] == "train",
        FEATURES,
    ].median().to_dict()

    # Synthetic observation for demonstration.
    reading = {
        "heart_rate": 109,
        "respiratory_rate": 26,
        "oxygen_saturation": 90,
        "systolic_bp": 131,
        "diastolic_bp": 88,
        "temperature_c": 36.8,
    }

    # Generate explanation.
    result = explain(
        bundle,
        reading,
        reference,
    )

    print("\nMODEL EXPLANATION")
    print("-" * 60)

    print(
        json.dumps(
            result,
            indent=4,
        )
    )

    print("\nFEATURE EFFECT RANKING")
    print("-" * 60)

    for position, effect in enumerate(
        result["effects"],
        start=1,
    ):

        print(
            f"{position}. "
            f"{effect['feature']}: "
            f"{effect['score_drop']:+.6f}"
        )

    print("\nASSESSMENT SUMMARY")
    print("-" * 60)

    print(
        "Model version:",
        result["version"],
    )

    print(
        "Anomaly score:",
        round(result["score"], 6),
    )

    print(
        "Threshold:",
        round(result["threshold"], 6),
    )

    print(
        "Anomaly detected:",
        result["flagged"],
    )

    print(
        "Largest absolute feature effect:",
        result["effects"][0]["feature"],
    )

    print("\nSynthetic demonstration only.")
    print("Feature effects are model sensitivity estimates.")
    print("No clinical interpretation is implied.")

    print("=" * 60)