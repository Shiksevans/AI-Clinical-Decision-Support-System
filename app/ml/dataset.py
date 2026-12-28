"""
WardLight AI synthetic dataset generator.

Educational software testing only.
Contains no real patient records or clinical labels.
"""

from pathlib import Path

import numpy as np
import pandas as pd


FEATURES = [
    "heart_rate",
    "respiratory_rate",
    "oxygen_saturation",
    "systolic_bp",
    "diastolic_bp",
    "temperature_c",
]


def generate(rows=10000, seed=42):
    """Generate reproducible synthetic observations."""

    if (
        type(rows) is not int
        or rows < 50
        or rows % 50
    ):

        raise ValueError(
            "rows must be a positive multiple of 50"
        )

    rng = np.random.default_rng(seed)

    # Generate random numerical variables.
    z = rng.normal(size=(rows, 7))

    shared = z[:, 0]

    systolic = 120 + 12 * z[:, 4]

    # Construct synthetic measurement features.
    frame = pd.DataFrame({

        "heart_rate": (
            78 + 7 * shared + 8 * z[:, 1]
        ),

        "respiratory_rate": (
            16 + 2 * shared + 2 * z[:, 2]
        ),

        "oxygen_saturation": (
            97 - shared + z[:, 3]
        ),

        "systolic_bp": systolic,

        "diastolic_bp": (
            systolic - 42 + 6 * z[:, 5]
        ),

        "temperature_c": (
            36.8 + 0.2 * shared + 0.3 * z[:, 6]
        ),
    })

    # Reserve 20 percent for testing.
    test_size = rows // 5

    order = rng.permutation(rows)

    frame["split"] = "train"

    frame.loc[
        order[:test_size],
        "split"
    ] = "test"

    # Artificial anomaly benchmark.
    frame["injected_shift"] = 0

    shifted = order[:test_size // 10]

    frame.loc[
        shifted,
        "injected_shift"
    ] = 1

    frame.loc[shifted, "heart_rate"] += 35

    frame.loc[shifted, "respiratory_rate"] += 8

    frame.loc[shifted, "oxygen_saturation"] -= 6

    # Format integer measurements.
    for name in FEATURES[:-1]:

        frame[name] = (
            frame[name]
            .round()
            .clip(lower=1)
            .astype(int)
        )

    # Preserve percentage constraints.
    frame["oxygen_saturation"] = (
        frame["oxygen_saturation"]
        .clip(upper=100)
    )

    # Preserve blood pressure consistency.
    frame["diastolic_bp"] = np.minimum(
        frame["diastolic_bp"],
        frame["systolic_bp"],
    )

    # Preserve temperature precision.
    frame["temperature_c"] = (
        frame["temperature_c"].round(1)
    )

    return frame


if __name__ == "__main__":

    data = generate()

    path = (
        Path("data")
        / "wardlight_synthetic_v1.csv"
    )

    path.parent.mkdir(
        exist_ok=True
    )

    data.to_csv(
        path,
        index=False,
        mode="x",
    )

    print(
        pd.crosstab(
            data["split"],
            data["injected_shift"],
        )
    )

    print(path.resolve())