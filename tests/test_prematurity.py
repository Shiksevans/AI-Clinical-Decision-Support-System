import unittest

from datetime import (
    date,
    datetime,
    time,
    timedelta,
    timezone,
)

from app.services.prematurity import (
    gestation_days,
    perinatal_age,
)


DOB = date(2024, 1, 1)

START = datetime(
    2024, 1, 1, 9,
    tzinfo=timezone.utc,
)


def case(
    ga,
    days=0,
    clock=time(12),
    offset=180,
):
    return perinatal_age(
        DOB,
        as_of=START + timedelta(days=days),
        gestational_age_days=ga,
        local_birth_time=clock,
        utc_offset_minutes=offset,
    )


class PrematurityTests(unittest.TestCase):

    def test_parts(self):
        self.assertEqual(
            gestation_days(32, 4),
            228,
        )

    def test_invalid(self):
        for n in (
            True,
            224.5,
            139,
            315,
            -1,
        ):
            with self.assertRaises(ValueError):
                case(n)

    def test_extra_days(self):
        with self.assertRaises(ValueError):
            gestation_days(32, 7)

    def test_missing(self):
        self.assertIsNone(
            case(None)["preterm"]
        )

    def test_precision(self):
        for clock in (None, time(12)):

            result = case(
                224,
                70,
                clock,
                None,
            )

            self.assertIsNone(
                result["corrected"]
            )

            self.assertIsNone(
                result["postmenstrual"]
            )

    def test_preterm(self):
        self.assertTrue(
            case(258)["preterm"]
        )

    def test_boundary(self):
        self.assertEqual(
            case(259, 50)["status"],
            "not_preterm",
        )

    def test_due(self):
        self.assertEqual(
            case(224)["estimated_due_date"],
            "2024-02-26",
        )

    def test_before(self):
        self.assertEqual(
            case(224, 55)["days_to_term"],
            1,
        )

        self.assertIsNone(
            case(224, 55)["corrected"]
        )

    def test_zero(self):
        self.assertEqual(
            case(224, 56)["corrected"]["total_days"],
            0,
        )

    def test_history(self):
        result = case(224, 70)

        self.assertEqual(
            result["postmenstrual"]["weeks"],
            42,
        )

        self.assertEqual(
            result["corrected"]["weeks"],
            2,
        )

    def test_cutoff(self):
        self.assertEqual(
            case(224, 731)["status"],
            "outside_demo_window",
        )

    def test_before_birth(self):
        with self.assertRaises(ValueError):
            case(224, -1)
