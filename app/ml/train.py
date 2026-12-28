"""WardLight AI synthetic anomaly detection training."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)

from app.ml.dataset import FEATURES


DATA = Path(__file__).resolve().parents[2] / "data"


def train(df):
    """Train and evaluate the synthetic anomaly detector."""

    counts = df.groupby(
        ["split", "injected_shift"],
        dropna=False,
    ).size()

    expected = {
        ("train", 0): 8000,
        ("test", 0): 1800,
        ("test", 1): 200,
    }

    if counts.to_dict() != expected:
        raise ValueError(
            "Unexpected v1 split or shift labels"
        )

    # Select only measurement features.
    x = df[FEATURES].astype(float)

    if not np.isfinite(x.to_numpy()).all():
        raise ValueError(
            "Missing or non-finite measurements"
        )

    # Separate training and testing observations.
    mask = df["split"] == "train"

    fit = x[mask]
    test = x[~mask]

    y = df.loc[~mask, "injected_shift"]

    # Train exclusively on the training partition.
    model = IsolationForest(
        n_estimators=200,
        contamination="auto",
        random_state=42,
    )

    model.fit(fit)

    # Higher scores represent more unusual observations.
    scores = -model.score_samples(test)

    flags = scores > -model.offset_

    # Calculate evaluation metrics.
    tn, fp, fn, tp = confusion_matrix(
        y,
        flags,
        labels=[0, 1],
    ).ravel()

    precision, recall, f1, _ = (
        precision_recall_fscore_support(
            y,
            flags,
            average="binary",
            zero_division=0,
        )
    )

    # Report matching feature combinations across splits.
    shared = fit.drop_duplicates().merge(
        test.drop_duplicates(),
        on=FEATURES,
    )

    report = {
        "version": "1.0.0",
        "sklearn": sklearn.__version__,
        "features": list(FEATURES),
        "shared_combinations": len(shared),
        "threshold": float(-model.offset_),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "false_positive_rate": float(
            fp / (fp + tn)
        ),
        "roc_auc": float(
            roc_auc_score(y, scores)
        ),
        "average_precision": float(
            average_precision_score(y, scores)
        ),
    }

    return model, report


if __name__ == "__main__":

    dataset_path = DATA / "wardlight_synthetic_v1.csv"

    model_path = DATA / "isolation_v1.joblib"

    print("=" * 55)
    print("WARDLIGHT AI")
    print("Isolation Forest Training")
    print("=" * 55)

    df = pd.read_csv(dataset_path)

    print(f"Dataset rows: {len(df)}")
    print("Training model...")

    model, report = train(df)

    joblib.dump(
        {
            "model": model,
            "report": report,
        },
        model_path,
    )

    print("\nTraining completed successfully!")

    print("\nMODEL EVALUATION")
    print("-" * 55)

    print(json.dumps(report, indent=4))

    print("\nModel saved successfully!")
    print(model_path)