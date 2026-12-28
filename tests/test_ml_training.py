"""Automated tests for WardLight AI model training."""

import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

from sklearn.ensemble import IsolationForest

from app.ml.dataset import FEATURES, generate
from app.ml.train import train


class MLTrainingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.df = generate(
            rows=10000,
            seed=42,
        )

        cls.model, cls.report = train(cls.df)

        cls.test_data = cls.df.loc[
            cls.df["split"] == "test",
            FEATURES,
        ].astype(float)

    def test_model_type(self):

        self.assertIsInstance(
            self.model,
            IsolationForest,
        )

    def test_model_version(self):

        self.assertEqual(
            self.report["version"],
            "1.0.0",
        )

    def test_number_of_trees(self):

        self.assertEqual(
            len(self.model.estimators_),
            200,
        )

    def test_feature_count(self):

        self.assertEqual(
            self.model.n_features_in_,
            6,
        )

    def test_feature_names(self):

        self.assertEqual(
            list(self.model.feature_names_in_),
            list(FEATURES),
        )

    def test_target_leakage_prevention(self):

        features = list(
            self.model.feature_names_in_
        )

        self.assertNotIn(
            "injected_shift",
            features,
        )

        self.assertNotIn(
            "split",
            features,
        )

    def test_training_partition(self):

        training = self.df[
            self.df["split"] == "train"
        ]

        self.assertEqual(
            len(training),
            8000,
        )

        self.assertEqual(
            training["injected_shift"].sum(),
            0,
        )

    def test_confusion_matrix_total(self):

        total = (
            self.report["tn"]
            + self.report["fp"]
            + self.report["fn"]
            + self.report["tp"]
        )

        self.assertEqual(total, 2000)

        self.assertEqual(
            self.report["tp"] + self.report["fn"],
            200,
        )

        self.assertEqual(
            self.report["tn"] + self.report["fp"],
            1800,
        )

    def test_evaluation_metrics(self):

        metrics = [
            "precision",
            "recall",
            "f1",
            "false_positive_rate",
            "roc_auc",
            "average_precision",
        ]

        for metric in metrics:

            with self.subTest(metric=metric):

                value = self.report[metric]

                self.assertTrue(
                    np.isfinite(value)
                )

                self.assertGreaterEqual(
                    value,
                    0.0,
                )

                self.assertLessEqual(
                    value,
                    1.0,
                )

    def test_prediction_output(self):

        predictions = self.model.predict(
            self.test_data
        )

        self.assertEqual(
            len(predictions),
            2000,
        )

        self.assertTrue(
            set(predictions).issubset(
                {-1, 1}
            )
        )

    def test_missing_measurement(self):

        invalid = self.df.copy()

        invalid["heart_rate"] = (
            invalid["heart_rate"].astype(float)
        )

        invalid.loc[0, "heart_rate"] = np.nan

        with self.assertRaises(ValueError):

            train(invalid)

    def test_infinite_measurement(self):

        invalid = self.df.copy()

        invalid.loc[0, "temperature_c"] = np.inf

        with self.assertRaises(ValueError):

            train(invalid)

    def test_invalid_dataset_partition(self):

        invalid = self.df.copy()

        invalid.loc[0, "split"] = "invalid"

        with self.assertRaises(ValueError):

            train(invalid)

    def test_model_reproducibility(self):

        second_model, second_report = train(
            self.df.copy()
        )

        first_scores = self.model.score_samples(
            self.test_data
        )

        second_scores = second_model.score_samples(
            self.test_data
        )

        np.testing.assert_allclose(
            first_scores,
            second_scores,
        )

        self.assertEqual(
            self.report,
            second_report,
        )

    def test_model_persistence(self):

        with tempfile.TemporaryDirectory() as directory:

            path = (
                Path(directory)
                / "test_model.joblib"
            )

            joblib.dump(
                {
                    "model": self.model,
                    "report": self.report,
                },
                path,
            )

            self.assertTrue(path.exists())

            loaded = joblib.load(path)

            original_scores = (
                self.model.score_samples(
                    self.test_data
                )
            )

            loaded_scores = (
                loaded["model"].score_samples(
                    self.test_data
                )
            )

            np.testing.assert_allclose(
                original_scores,
                loaded_scores,
            )

            self.assertEqual(
                loaded["report"],
                self.report,
            )


if __name__ == "__main__":
    unittest.main()