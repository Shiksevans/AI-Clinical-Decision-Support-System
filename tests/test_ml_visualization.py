"""Automated visualization tests for WardLight AI."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
from PIL import Image

from app.ml import visualize as v
from app.ml.dataset import FEATURES, generate
from app.ml.train import train


class ChartTests(unittest.TestCase):

    def test_chart_export(self):

        names = {
            "01_confusion",
            "02_roc",
            "03_precision_recall",
            "04_scores",
            "05_comparison",
            "06_sensitivity",
        }

        with tempfile.TemporaryDirectory() as folder:

            root = Path(folder)

            # Generate independent test data.
            df = generate(
                rows=10000,
                seed=42,
            )

            model, _ = train(df)

            df.to_csv(
                root / "wardlight_synthetic_v1.csv",
                index=False,
            )

            # Save a temporary model fixture.
            joblib.dump(
                {
                    "model": model,
                    "features": FEATURES,
                    "threshold": 0.55,
                },
                root / "isolation_v1_1.joblib",
            )

            # Record existing Matplotlib figures.
            before = v.plt.get_fignums()

            # Generate charts inside the temporary folder.
            with patch.object(
                v, "DATA", root
            ), v.plt.rc_context():

                v.main()

            # Confirm all figures were closed.
            self.assertEqual(
                before,
                v.plt.get_fignums(),
            )

            files = list(
                (root / "charts").glob("*.png")
            )

            # Confirm all expected charts exist.
            self.assertEqual(
                {p.stem for p in files},
                names,
            )

            # Validate every exported chart.
            for path in files:

                with self.subTest(
                    chart=path.name
                ), Image.open(path) as img:

                    self.assertEqual(
                        img.format,
                        "PNG",
                    )

                    self.assertGreaterEqual(
                        img.width,
                        1000,
                    )

                    self.assertGreaterEqual(
                        img.height,
                        600,
                    )

                    # Detect blank images.
                    low, high = (
                        img.convert("L").getextrema()
                    )

                    self.assertGreater(
                        high - low,
                        80,
                    )


if __name__ == "__main__":
    unittest.main()