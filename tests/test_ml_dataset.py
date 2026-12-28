import unittest

import pandas as pd

from app.ml.dataset import FEATURES, generate


class DatasetTests(unittest.TestCase):

    # 1. Verify reproducible generation
    def test_repeatable(self):

        pd.testing.assert_frame_equal(
            generate(500),
            generate(500),
        )

    # 2. Verify different random seeds
    def test_seed_changes_values(self):

        self.assertFalse(
            generate(500, 1).equals(
                generate(500, 2)
            )
        )

    # 3. Verify training and testing distribution
    def test_split(self):

        data = generate()

        train = data[data["split"] == "train"]

        test = data[data["split"] == "test"]

        self.assertEqual(
            (len(train), len(test)),
            (8000, 2000),
        )

        self.assertEqual(
            train["injected_shift"].sum(),
            0,
        )

        self.assertEqual(
            test["injected_shift"].sum(),
            200,
        )

    # 4. Verify dataset quality
    def test_features(self):

        data = generate()

        self.assertEqual(
            list(data.columns),
            FEATURES + [
                "split",
                "injected_shift",
            ],
        )

        self.assertEqual(len(FEATURES), 6)

        self.assertFalse(
            data.isna().any().any()
        )

        self.assertTrue(
            data["oxygen_saturation"]
            .between(1, 100)
            .all()
        )

        self.assertTrue(
            (
                data["systolic_bp"]
                >= data["diastolic_bp"]
            ).all()
        )

        self.assertNotIn(
            "injected_shift",
            FEATURES,
        )

        self.assertNotIn(
            "split",
            FEATURES,
        )

    # 5. Reject invalid dataset sizes
    def test_invalid_size(self):

        for size in [0, -50, 75, 100.5]:

            with self.assertRaises(ValueError):

                generate(size)


if __name__ == "__main__":
    unittest.main()