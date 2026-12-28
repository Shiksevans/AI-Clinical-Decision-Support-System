"""Automated tests for WardLight AI explanations."""

import unittest
from types import SimpleNamespace

from app.ml.dataset import FEATURES
from app.ml.explain import explain


class ExplanationTests(unittest.TestCase):

    def setUp(self):

        model = SimpleNamespace(
            feature_names_in_=FEATURES,
            score_samples=lambda x: (
                -x["heart_rate"].to_numpy() / 200
            ),
        )

        self.bundle = {
            "model": model,
            "features": FEATURES,
            "threshold": 0.5,
            "version": "test",
        }

        self.row = dict.fromkeys(
            FEATURES,
            100,
        )

        self.ref = dict(
            self.row,
            heart_rate=80,
        )

    def test_effects(self):

        result = explain(
            self.bundle,
            self.row,
            self.ref,
        )

        effects = result["effects"]

        self.assertEqual(
            len(effects),
            6,
        )

        self.assertEqual(
            effects[0]["feature"],
            "heart_rate",
        )

        self.assertAlmostEqual(
            effects[0]["score_drop"],
            0.1,
        )

        self.assertTrue(
            all(
                effect["score_drop"] == 0
                for effect in effects[1:]
            )
        )

    def test_threshold(self):

        result = explain(
            self.bundle,
            self.row,
            self.ref,
        )

        self.assertFalse(
            result["flagged"]
        )

        self.row["heart_rate"] = 101

        result = explain(
            self.bundle,
            self.row,
            self.ref,
        )

        self.assertTrue(
            result["flagged"]
        )

    def test_invalid_inputs(self):

        invalid_rows = [
            {},
            dict(
                self.row,
                heart_rate=float("nan"),
            ),
            dict(
                self.row,
                extra=1,
            ),
        ]

        for row in invalid_rows:

            with self.subTest(row=row):

                with self.assertRaises(ValueError):

                    explain(
                        self.bundle,
                        row,
                        self.ref,
                    )


if __name__ == "__main__":
    unittest.main()