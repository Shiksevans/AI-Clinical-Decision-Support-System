"""Automated tests for WardLight AI threshold calibration."""

import unittest
from unittest.mock import Mock

import numpy as np

from app.ml.calibrate import cutoff, flags
from app.ml.dataset import FEATURES, generate
from app.ml.train import train


class MLCalibrationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.df = generate(
            rows=10000,
            seed=42,
        )

        cls.model, cls.report = train(cls.df)

        cls.fresh = generate(
            rows=10000,
            seed=43,
        )

        cls.calibration = cls.fresh.loc[
            cls.fresh["split"] == "train",
            FEATURES,
        ]

        cls.scores = -cls.model.score_samples(
            cls.calibration
        )

        cls.threshold = cutoff(
            cls.scores,
            rate=0.05,
        )

    def test_threshold_is_float(self):

        self.assertIsInstance(
            self.threshold,
            float,
        )

    def test_threshold_is_finite(self):

        self.assertTrue(
            np.isfinite(self.threshold)
        )

    def test_threshold_reproducibility(self):

        repeated = cutoff(
            self.scores.copy(),
            rate=0.05,
        )

        self.assertEqual(
            self.threshold,
            repeated,
        )

    def test_calibration_dataset_size(self):

        self.assertEqual(
            len(self.calibration),
            8000,
        )

    def test_calibration_has_no_injected_shifts(self):

        calibration_rows = self.fresh[
            self.fresh["split"] == "train"
        ]

        self.assertEqual(
            calibration_rows["injected_shift"].sum(),
            0,
        )

    def test_calibration_target_rate(self):

        detected = flags(
            self.model,
            self.calibration,
            self.threshold,
        )

        observed_rate = detected.mean()

        self.assertLessEqual(
            observed_rate,
            0.05,
        )

    def test_known_quantile(self):

        scores = np.array([
            0.1,
            0.2,
            0.3,
            0.4,
            0.5,
        ])

        result = cutoff(
            scores,
            rate=0.25,
        )

        self.assertAlmostEqual(
            result,
            0.4,
        )

    def test_empty_scores(self):

        with self.assertRaises(ValueError):

            cutoff([])

    def test_nan_scores(self):

        with self.assertRaises(ValueError):

            cutoff([
                0.2,
                np.nan,
                0.5,
            ])

    def test_infinite_scores(self):

        with self.assertRaises(ValueError):

            cutoff([
                0.2,
                np.inf,
                0.5,
            ])

    def test_invalid_score_dimensions(self):

        with self.assertRaises(ValueError):

            cutoff([
                [0.1, 0.2],
                [0.3, 0.4],
            ])

    def test_invalid_target_rates(self):

        for rate in [
            -1,
            -0.1,
            0,
            1,
            1.5,
            np.nan,
        ]:

            with self.subTest(rate=rate):

                with self.assertRaises(ValueError):

                    cutoff(
                        self.scores,
                        rate=rate,
                    )

    def test_lower_rate_increases_threshold(self):

        strict_threshold = cutoff(
            self.scores,
            rate=0.01,
        )

        relaxed_threshold = cutoff(
            self.scores,
            rate=0.10,
        )

        self.assertGreaterEqual(
            strict_threshold,
            relaxed_threshold,
        )

    def test_threshold_boundary(self):

        mock_model = Mock()

        mock_model.score_samples.return_value = (
            np.array([
                -0.40,
                -0.50,
                -0.60,
            ])
        )

        predictions = flags(
            mock_model,
            np.zeros((3, 6)),
            threshold=0.50,
        )

        np.testing.assert_array_equal(
            predictions,
            [False, False, True],
        )

    def test_calibration_reduces_false_positives(self):

        unshifted = self.df.loc[
            (self.df["split"] == "test")
            & (self.df["injected_shift"] == 0),
            FEATURES,
        ]

        original = flags(
            self.model,
            unshifted,
            -self.model.offset_,
        )

        calibrated = flags(
            self.model,
            unshifted,
            self.threshold,
        )

        self.assertLess(
            calibrated.sum(),
            original.sum(),
        )


if __name__ == "__main__":
    unittest.main()