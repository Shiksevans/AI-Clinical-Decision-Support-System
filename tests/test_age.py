import unittest

from datetime import date, datetime, time

from app.services.age import calculate_age


def age(birth, at, clock=None, offset=None):

    return calculate_age(
        date.fromisoformat(birth),
        as_of=datetime.fromisoformat(at),
        local_birth_time=clock,
        utc_offset_minutes=offset,
    )


class AgeTests(unittest.TestCase):

    def test_unknown_time(self):

        r = age(
            "2026-12-28",
            "2026-12-29T00:15+03:00",
        )

        self.assertEqual(
            r["calendar_days"],
            1,
        )

        for key in (
            "minutes",
            "hours",
            "days",
            "weeks",
            "remaining_days",
        ):
            self.assertIsNone(r[key])

    def test_unknown_offset(self):

        r = age(
            "2026-01-01",
            "2026-01-02T03:00Z",
            time(2),
        )

        self.assertEqual(
            r["precision"],
            "date_only",
        )

    def test_midnight(self):

        r = age(
            "2026-01-01",
            "2026-01-01T00:00Z",
            time(0),
            0,
        )

        self.assertEqual(r["minutes"], 0)

    def test_offset(self):

        r = age(
            "2026-12-29",
            "2026-12-28T22:15Z",
            time(0, 30),
            180,
        )

        self.assertEqual(r["minutes"], 45)
        self.assertEqual(r["calendar_days"], 0)

    def test_partial_hour(self):

        r = age(
            "2026-01-01",
            "2026-01-02T00:59:59Z",
            time(1),
            0,
        )

        self.assertEqual(
            (r["hours"], r["days"]),
            (23, 0),
        )

    def test_weeks(self):

        r = age(
            "2026-01-01",
            "2026-02-15T00:00Z",
            time(0),
            0,
        )

        self.assertEqual(
            (r["weeks"], r["remaining_days"]),
            (6, 3),
        )

    def test_leap_birthday(self):

        r = age(
            "2024-02-29",
            "2025-02-28T00:00Z",
        )

        self.assertEqual(r["years"], 1)

    def test_month_end(self):

        first = age(
            "2024-01-31",
            "2024-02-29T12:00Z",
        )

        second = age(
            "2024-01-31",
            "2024-03-30T12:00Z",
        )

        self.assertEqual(
            first["calendar_months"],
            1,
        )

        self.assertEqual(
            second["calendar_months"],
            1,
        )

    def test_historical(self):

        r = age(
            "1992-04-14",
            "2020-04-13T12:00Z",
        )

        self.assertEqual(
            (r["years"], r["remaining_months"]),
            (27, 11),
        )

    def test_future_date(self):

        with self.assertRaises(ValueError):
            age(
                "2026-02-02",
                "2026-02-01T12:00Z",
            )

    def test_before_birth(self):

        with self.assertRaises(ValueError):
            age(
                "2026-02-02",
                "2026-02-02T11:59Z",
                time(12),
                0,
            )

    def test_naive(self):

        with self.assertRaises(ValueError):
            age(
                "2026-01-01",
                "2026-01-01T12:00",
            )

    def test_bad_offset(self):

        cases = [
            (None, 180),
            (time(0), 841),
            (time(0), True),
        ]

        for clock, offset in cases:

            with self.assertRaises(ValueError):
                age(
                    "2026-01-01",
                    "2026-01-02T12:00Z",
                    clock,
                    offset,
                )
