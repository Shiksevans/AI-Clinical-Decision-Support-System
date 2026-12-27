import unittest

from decimal import Decimal

from app.services.alert_rules import (
    DemoPolicy,
    component,
    evaluate_demo,
)


BASE = {
    "heart_rate": 82,
    "respiratory_rate": 18,
    "systolic_bp": 120,
    "temperature_c": Decimal("36.7"),
}


def run_demo(**changes):

    return evaluate_demo(
        {**BASE, **changes},
        eligible_adult=True,
    )


class AlertRuleTests(unittest.TestCase):

    def check_bands(self, field, values, expected):

        for value, points in zip(
            values,
            expected,
            strict=True,
        ):

            with self.subTest(
                field=field,
                value=value,
            ):
                self.assertEqual(
                    component(field, value)[1],
                    points,
                )

    def test_pulse_edges(self):

        self.check_bands(
            "heart_rate",
            [40, 41, 50, 51, 90, 91, 110, 111, 130, 131],
            [3, 1, 1, 0, 0, 1, 1, 2, 2, 3],
        )

    def test_respiration_edges(self):

        self.check_bands(
            "respiratory_rate",
            [8, 9, 11, 12, 20, 21, 24, 25],
            [3, 1, 1, 0, 0, 2, 2, 3],
        )

    def test_pressure_edges(self):

        self.check_bands(
            "systolic_bp",
            [90, 91, 100, 101, 110, 111, 219, 220],
            [3, 2, 2, 1, 1, 0, 0, 3],
        )

    def test_temperature_edges(self):

        self.check_bands(
            "temperature_c",
            [35, 35.1, 36, 36.1, 38, 38.1, 39, 39.1],
            [3, 1, 1, 0, 0, 1, 1, 2],
        )

    def test_no_flags(self):

        self.assertEqual(run_demo(), [])

    def test_multiple_flags(self):

        rows = run_demo(
            heart_rate=112,
            respiratory_rate=25,
        )

        self.assertEqual(
            [row["severity"] for row in rows],
            ["MODERATE", "HIGH"],
        )

        self.assertEqual(
            len({row["rule_code"] for row in rows}),
            2,
        )

    def test_explanation(self):

        row, = run_demo(heart_rate=112)

        self.assertIn(
            "112 bpm",
            row["explanation"],
        )

        self.assertIn(
            "110 < heart_rate <= 130",
            row["trigger_condition"],
        )

        self.assertIn(
            "NEWS2",
            row["reference_source"],
        )

    def test_policy_version(self):

        data = {
            **BASE,
            "heart_rate": 112,
            "respiratory_rate": 25,
        }

        rows = evaluate_demo(
            data,
            eligible_adult=True,
            policy=DemoPolicy(3),
        )

        self.assertEqual(len(rows), 1)

        self.assertEqual(
            rows[0]["measurement"],
            "respiratory_rate",
        )

        self.assertNotEqual(
            rows[0]["rule_version"],
            run_demo(
                respiratory_rate=25
            )[0]["rule_version"],
        )

    def test_invalid_policy(self):

        for value in [True, 0, 4, "1", 1.5]:

            with self.assertRaises(ValueError):
                DemoPolicy(value)

    def test_missing_reading(self):

        with self.assertRaises(ValueError):

            evaluate_demo(
                {"heart_rate": 112},
                eligible_adult=True,
            )

    def test_invalid_reading(self):

        for value in [
            True,
            None,
            -1,
            3.5,
            float("inf"),
            float("nan"),
        ]:

            with self.assertRaises(ValueError):
                run_demo(heart_rate=value)

        with self.assertRaises(ValueError):
            run_demo(temperature_c=36.75)

    def test_scope_guard(self):

        with self.assertRaises(ValueError):

            evaluate_demo(
                BASE,
                eligible_adult=False,
            )


if __name__ == "__main__":
    unittest.main()