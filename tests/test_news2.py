import unittest

from app.services.news2 import score_demo


BASE = {
    "heart_rate": 82,
    "respiratory_rate": 18,
    "systolic_bp": 120,
    "temperature_c": 36.7,
    "oxygen_saturation": 98,
    "supplemental_oxygen": False,
    "consciousness": "A",
}


def run_case(scale=1, **changes):

    return score_demo(
        BASE | changes,
        age=36,
        pregnant=False,
        scale=scale,
        scale2_confirmed=(scale == 2),
    )


class NewsTests(unittest.TestCase):

    # 1. Baseline scoring
    def test_baseline(self):

        self.assertEqual(
            run_case()["total"],
            0,
        )

    # 2. Previous synthetic observation
    def test_previous_case(self):

        result = run_case(
            heart_rate=112,
            respiratory_rate=25,
        )

        self.assertEqual(
            result["total"],
            5,
        )

        self.assertEqual(
            result["three_point_fields"],
            ["respiratory_rate"],
        )

    # 3. Oxygen Scale 1 boundaries
    def test_scale_one(self):

        for sat, expected in zip(
            range(91, 97),
            [3, 2, 2, 1, 1, 0],
        ):

            result = run_case(
                oxygen_saturation=sat
            )

            self.assertEqual(
                result["total"],
                expected,
            )

    # 4. Oxygen Scale 2 boundaries
    def test_scale_two(self):

        expected_scores = [
            3, 2, 2, 1, 1,
            0, 0, 0, 0, 0,
            1, 1, 2, 2, 3,
        ]

        for sat, expected in zip(
            range(83, 98),
            expected_scores,
        ):

            result = run_case(
                2,
                oxygen_saturation=sat,
                supplemental_oxygen=True,
            )

            self.assertEqual(
                result["total"],
                expected + 2,
            )

            air = run_case(
                2,
                oxygen_saturation=sat,
            )

            self.assertEqual(
                air["total"],
                expected if sat <= 92 else 0,
            )

    # 5. Consciousness scoring
    def test_consciousness(self):

        for state in "CVPU":

            result = run_case(
                consciousness=state,
            )

            self.assertEqual(
                result["total"],
                3,
            )

    # 6. Reject missing measurements
    def test_missing(self):

        for key in BASE:

            with self.assertRaises(ValueError):

                run_case(**{key: None})

    # 7. Eligibility safeguards
    def test_scope(self):

        cases = [
            (17, False, 1),
            (36, True, 1),
            (36, False, 2),
            (36, False, 3),
        ]

        for age, pregnant, scale in cases:

            with self.assertRaises(ValueError):

                score_demo(
                    BASE,
                    age=age,
                    pregnant=pregnant,
                    scale=scale,
                )


if __name__ == "__main__":
    unittest.main()