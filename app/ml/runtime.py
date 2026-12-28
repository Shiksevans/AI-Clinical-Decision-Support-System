"""Load local simulation resources without an HTTP dependency."""
from math import isfinite
from pathlib import Path

import joblib
import pandas as pd

from app.ml.dataset import FEATURES
from app.ml.explain import explain


class ModelUnavailable(RuntimeError):
    pass


def load_resources(directory: Path):

    try:

        # Load the trusted local calibrated model.
        bundle = joblib.load(
            directory / "isolation_v1_1.joblib"
        )

        # Load synthetic reference observations.
        df = pd.read_csv(
            directory / "wardlight_synthetic_v1.csv"
        )

        train = df.loc[
            df["split"] == "train"
        ]

        # Validate the training partition.
        if (
            len(train) != 8000
            or not train["injected_shift"].eq(0).all()
        ):

            raise ValueError(
                "Unexpected training partition"
            )

        # Calculate reference medians using training data.
        reference = train[
            FEATURES
        ].median().to_dict()

        # Validate model metadata.
        if (
            bundle["version"] != "1.1.0"
            or not isfinite(bundle["threshold"])
        ):

            raise ValueError(
                "Unexpected model metadata"
            )

        # Verify model compatibility and inference.
        explain(
            bundle,
            reference,
            reference,
        )

        if not 0 <= bundle["threshold"] <= 1:
            raise ValueError("Threshold out of range")
        return bundle, reference
    except Exception as exc:
        raise ModelUnavailable("Check local model and dataset.") from exc
