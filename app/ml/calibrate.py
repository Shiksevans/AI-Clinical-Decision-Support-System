"""WardLight AI anomaly detection threshold calibration."""

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import confusion_matrix

from app.ml.dataset import FEATURES, generate
from app.ml.train import DATA


def cutoff(scores, rate=0.05):
    """Calculate a threshold from synthetic calibration scores."""

    values = np.asarray(scores, dtype=float)

    if (
        values.ndim != 1
        or not values.size
        or not np.isfinite(values).all()
    ):
        raise ValueError("Expected finite scores")

    if not 0 < rate < 1:
        raise ValueError("Invalid flag rate")

    return float(
        np.quantile(
            values,
            1 - rate,
            method="higher",
        )
    )


def flags(model, x, threshold):
    """Identify observations exceeding the selected threshold."""

    return -model.score_samples(x) > threshold


if __name__ == "__main__":

    print("=" * 60)
    print("WARDLIGHT AI")
    print("Isolation Forest Threshold Calibration")
    print("=" * 60)

    # Load the original trained model.
    bundle = joblib.load(
        DATA / "isolation_v1.joblib"
    )

    model = bundle["model"]

    # Generate independent synthetic calibration data.
    fresh = generate(
        rows=10000,
        seed=43,
    )

    calibration = fresh.loc[
        fresh["split"] == "train",
        FEATURES,
    ]

    print(
        "Calibration observations:",
        len(calibration),
    )

    # Set the threshold using calibration data only.
    threshold = cutoff(
        -model.score_samples(calibration)
    )

    # Load the existing test observations for comparison.
    df = pd.read_csv(
        DATA / "wardlight_synthetic_v1.csv"
    )

    test = df.loc[
        df["split"] == "test"
    ]

    print("\nMODEL PERFORMANCE COMPARISON")

    for name, limit in [
        ("Original", -model.offset_),
        ("Calibrated", threshold),
    ]:

        predicted = flags(
            model,
            test[FEATURES],
            limit,
        )

        tn, fp, fn, tp = confusion_matrix(
            test["injected_shift"],
            predicted,
            labels=[0, 1],
        ).ravel()

        precision = (
            tp / (tp + fp)
            if tp + fp else 0
        )

        recall = (
            tp / (tp + fn)
            if tp + fn else 0
        )

        f1 = (
            2 * precision * recall
            / (precision + recall)
            if precision + recall else 0
        )

        fpr = (
            fp / (fp + tn)
            if fp + tn else 0
        )

        print("\n" + "-" * 50)
        print(name.upper(), "MODEL")
        print("-" * 50)

        print(f"Threshold: {limit:.6f}")
        print(f"True negatives: {tn}")
        print(f"False positives: {fp}")
        print(f"False negatives: {fn}")
        print(f"True positives: {tp}")

        print(f"Precision: {precision:.2%}")
        print(f"Recall: {recall:.2%}")
        print(f"F1 score: {f1:.2%}")
        print(f"False positive rate: {fpr:.2%}")

    # Save the calibrated decision threshold separately.
    calibrated_path = DATA / "isolation_v1_1.joblib"

    joblib.dump(
        {
            "model": model,
            "threshold": threshold,
            "features": list(FEATURES),
            "version": "1.1.0",
            "calibration_seed": 43,
            "target_rate": 0.05,
        },
        calibrated_path,
    )

    print("\n" + "=" * 60)
    print("Calibration completed successfully!")
    print("Calibrated model saved to:")
    print(calibrated_path)
    print("=" * 60)