"""Automated tests for WardLight AI inference endpoints."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import joblib

from fastapi.testclient import TestClient

from app.main import app
from app.ml.dataset import FEATURES, generate
from app.ml.train import train
from app.routers import ai


class AIAPITests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        # Create isolated testing resources.
        folder = TemporaryDirectory()

        cls.addClassCleanup(folder.cleanup)

        root = Path(folder.name)

        # Generate synthetic test fixtures.
        df = generate(
            rows=10000,
            seed=42,
        )

        model, _ = train(df)

        df.to_csv(
            root / "wardlight_synthetic_v1.csv",
            index=False,
        )

        # Synthetic observation.
        cls.row = {
            "heart_rate": 109,
            "respiratory_rate": 26,
            "oxygen_saturation": 90,
            "systolic_bp": 131,
            "diastolic_bp": 88,
            "temperature_c": 36.8,
        }

        # Save an isolated model fixture.
        joblib.dump(
            {
                "model": model,
                "features": FEATURES,
                "threshold": 0.55,
                "version": "1.1.0",
            },
            root / "isolation_v1_1.joblib",
        )

        # Redirect the API to temporary resources.
        cls.enterClassContext(
            patch.object(
                ai,
                "DATA",
                root,
            )
        )

        cls.client = cls.enterClassContext(
            TestClient(app)
        )

    def setUp(self):

        ai.resources.cache_clear()

        self.addCleanup(
            ai.resources.cache_clear
        )

    # --------------------------------------------------
    # Test 1: AI health
    # --------------------------------------------------

    def test_health(self):

        response = self.client.get(
            "/ai/health"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            response.json()["simulation_only"]
        )

    # --------------------------------------------------
    # Test 2: Model metadata
    # --------------------------------------------------

    def test_metadata(self):

        response = self.client.get(
            "/ai/model-info"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        info = response.json()

        self.assertEqual(
            info["features"],
            list(FEATURES),
        )

        self.assertEqual(
            info["version"],
            "1.1.0",
        )

        self.assertEqual(
            info["threshold"],
            0.55,
        )

    # --------------------------------------------------
    # Test 3: Calibrated threshold enforcement
    # --------------------------------------------------

    def test_calibrated_decision(self):

        bundle, _ = ai.resources()

        with patch.dict(
            bundle,
            threshold=0.9,
        ):

            response = self.client.post(
                "/ai/predict",
                json=self.row,
            )

            self.assertEqual(
                response.status_code,
                200,
            )

            result = response.json()

            self.assertGreater(
                result["score"],
                0.55,
            )

            self.assertFalse(
                result["flagged"]
            )

    # --------------------------------------------------
    # Test 4: Explainable AI consistency
    # --------------------------------------------------

    def test_explanation(self):

        prediction_response = self.client.post(
            "/ai/predict",
            json=self.row,
        )

        explanation_response = self.client.post(
            "/ai/explain",
            json=self.row,
        )

        self.assertEqual(
            prediction_response.status_code,
            200,
        )

        self.assertEqual(
            explanation_response.status_code,
            200,
        )

        pred = prediction_response.json()

        detail = explanation_response.json()

        self.assertTrue(
            pred["flagged"]
        )

        self.assertTrue(
            pred["simulation_only"]
        )

        # Both endpoints must agree.
        for key in pred:

            self.assertEqual(
                pred[key],
                detail[key],
            )

        effects = detail["effects"]

        self.assertCountEqual(
            [
                effect["feature"]
                for effect in effects
            ],
            FEATURES,
        )

        drops = [
            abs(effect["score_drop"])
            for effect in effects
        ]

        self.assertEqual(
            drops,
            sorted(
                drops,
                reverse=True,
            ),
        )

    # --------------------------------------------------
    # Test 5: Invalid observation rejection
    # --------------------------------------------------

    def test_validation(self):

        routes = [
            "/ai/predict",
            "/ai/explain",
        ]

        invalid_changes = [
            {"oxygen_saturation": 101},
            {"heart_rate": -1},
            {"systolic_bp": 70},
            {"extra": True},
        ]

        for route in routes:

            for change in invalid_changes:

                with self.subTest(
                    route=route,
                    change=change,
                ):

                    response = self.client.post(
                        route,
                        json=self.row | change,
                    )

                    self.assertEqual(
                        response.status_code,
                        422,
                    )

    # --------------------------------------------------
    # Test 6: Missing model handling
    # --------------------------------------------------

    def test_missing_model(self):

        with TemporaryDirectory() as empty, patch.object(
            ai,
            "DATA",
            Path(empty),
        ):

            response = self.client.get(
                "/ai/health"
            )

            self.assertEqual(
                response.status_code,
                503,
            )

            for route in [
                "/ai/predict",
                "/ai/explain",
            ]:

                response = self.client.post(
                    route,
                    json=self.row,
                )

                self.assertEqual(
                    response.status_code,
                    503,
                )

            # The main application must remain available.
            response = self.client.get(
                "/health"
            )

            self.assertEqual(
                response.status_code,
                200,
            )


if __name__ == "__main__":
    unittest.main()