import unittest

from datetime import date, datetime
from dataclasses import replace

from app.services.eligibility import (
    AssessmentContext,
    calendar_age,
    evaluate_eligibility,
    population_label,
)


class PopulationEligibilityTests(unittest.TestCase):

    def setUp(self):

        self.adult = AssessmentContext(
            date_of_birth=date(1990, 5, 15),
            observation_date=date(2026, 12, 29),
            eligible_adult_demo=True,
            pregnant=False,
            postpartum=False,
            simulation_only=True,
            patient_active=True,
            ai_model_population_confirmed=True,
            supported_setting=True,
        )

    def evaluate(self, **changes):

        return evaluate_eligibility(
            replace(self.adult, **changes)
        )

    def test_01_adult_age(self):

        self.assertEqual(
            self.evaluate().age_years,
            36,
        )

    def test_02_adult_news2(self):

        self.assertTrue(
            self.evaluate().news2.eligible
        )

    def test_03_adult_alerts(self):

        self.assertTrue(
            self.evaluate().adult_alerts.eligible
        )

    def test_04_adult_ai(self):

        self.assertTrue(
            self.evaluate().ai_assessment.eligible
        )

    def test_05_newborn(self):

        result = self.evaluate(
            date_of_birth=date(2026, 12, 29)
        )

        self.assertEqual(result.calendar_days, 0)
        self.assertFalse(result.news2.eligible)

    def test_06_infant(self):

        result = self.evaluate(
            date_of_birth=date(2026, 12, 20)
        )

        self.assertEqual(
            result.population,
            "under_one_year",
        )

        self.assertEqual(result.calendar_days, 9)

        self.assertFalse(
            result.ai_assessment.eligible
        )

    def test_07_child(self):

        result = self.evaluate(
            date_of_birth=date(2018, 6, 1)
        )

        self.assertEqual(
            result.population,
            "paediatric",
        )

        self.assertFalse(result.news2.eligible)

    def test_08_seventeen_year_old(self):

        result = self.evaluate(
            date_of_birth=date(2008, 12, 30)
        )

        self.assertEqual(result.age_years, 17)
        self.assertFalse(result.adult_alerts.eligible)

    def test_09_eighteenth_birthday(self):

        result = self.evaluate(
            date_of_birth=date(2008, 12, 29)
        )

        self.assertEqual(result.age_years, 18)
        self.assertTrue(result.news2.eligible)

    def test_10_older_adult(self):

        result = self.evaluate(
            date_of_birth=date(1940, 1, 1)
        )

        self.assertEqual(result.age_years, 86)
        self.assertTrue(result.news2.eligible)

    def test_11_missing_birth_date(self):

        result = self.evaluate(
            date_of_birth=None
        )

        self.assertIsNone(result.age_years)
        self.assertFalse(result.news2.eligible)

    def test_12_birth_after_observation(self):

        result = self.evaluate(
            date_of_birth=date(2027, 1, 1)
        )

        self.assertFalse(
            result.documentation.eligible
        )

    def test_13_pregnancy(self):

        result = self.evaluate(pregnant=True)

        self.assertFalse(result.news2.eligible)
        self.assertFalse(result.adult_alerts.eligible)
        self.assertFalse(result.ai_assessment.eligible)

    def test_14_unknown_pregnancy(self):

        result = self.evaluate(pregnant=None)

        self.assertFalse(result.news2.eligible)

    def test_15_postpartum(self):

        result = self.evaluate(postpartum=True)

        self.assertFalse(result.news2.eligible)
        self.assertFalse(result.ai_assessment.eligible)

    def test_16_unknown_postpartum(self):

        result = self.evaluate(postpartum=None)

        self.assertFalse(result.news2.eligible)

    def test_17_inactive_patient(self):

        result = self.evaluate(patient_active=False)

        self.assertFalse(
            result.documentation.eligible
        )

        self.assertFalse(result.news2.eligible)

    def test_18_simulation_only(self):

        result = self.evaluate(simulation_only=False)

        self.assertFalse(
            result.documentation.eligible
        )

        self.assertFalse(
            result.ai_assessment.eligible
        )

    def test_19_unconfirmed_adult(self):

        result = self.evaluate(
            eligible_adult_demo=False
        )

        self.assertFalse(result.news2.eligible)

    def test_20_model_population(self):

        result = self.evaluate(
            ai_model_population_confirmed=False
        )

        self.assertFalse(
            result.ai_assessment.eligible
        )

        self.assertTrue(result.news2.eligible)

    def test_21_unknown_setting(self):

        result = self.evaluate(
            supported_setting=None
        )

        self.assertFalse(result.news2.eligible)

    def test_22_unsupported_setting(self):

        result = self.evaluate(
            supported_setting=False
        )

        self.assertFalse(result.adult_alerts.eligible)

    def test_23_child_documentation(self):

        result = self.evaluate(
            date_of_birth=date(2020, 1, 1)
        )

        self.assertTrue(
            result.documentation.eligible
        )

        self.assertFalse(
            result.ai_assessment.eligible
        )

    def test_24_pregnancy_documentation(self):

        result = self.evaluate(pregnant=True)

        self.assertTrue(
            result.documentation.eligible
        )

    def test_25_multiple_reasons(self):

        result = self.evaluate(
            date_of_birth=None,
            pregnant=None,
            postpartum=None,
            eligible_adult_demo=False,
        )

        self.assertGreaterEqual(
            len(result.news2.reasons),
            4,
        )

    def test_26_serialization(self):

        result = self.evaluate().to_dict()

        self.assertIn("policy_version", result)
        self.assertIn("news2", result)
        self.assertIn("ai_assessment", result)

    def test_27_historical_age(self):

        result = self.evaluate(
            date_of_birth=date(2000, 1, 1),
            observation_date=date(2015, 1, 1),
        )

        self.assertEqual(result.age_years, 15)
        self.assertFalse(result.news2.eligible)

    def test_28_leap_year(self):

        self.assertEqual(
            calendar_age(
                date(2004, 2, 29),
                date(2024, 2, 29),
            ),
            20,
        )

    def test_29_birth_precedes_record(self):

        with self.assertRaises(ValueError):

            calendar_age(
                date(2026, 1, 2),
                date(2026, 1, 1),
            )

    def test_30_invalid_date_type(self):

        result = self.evaluate(
            date_of_birth=datetime(2020, 1, 1)
        )

        self.assertFalse(result.news2.eligible)

    def test_31_negative_population_age(self):

        with self.assertRaises(ValueError):

            population_label(-1)

    def test_32_unknown_population(self):

        self.assertEqual(
            population_label(None),
            "unknown",
        )

    def test_33_conservative_defaults(self):

        result = evaluate_eligibility(
            AssessmentContext(
                date_of_birth=date(1990, 1, 1),
                observation_date=date(2026, 1, 1),
            )
        )

        self.assertTrue(
            result.documentation.eligible
        )

        self.assertFalse(result.news2.eligible)
        self.assertFalse(result.adult_alerts.eligible)
        self.assertFalse(result.ai_assessment.eligible)

    def test_34_invalid_context(self):

        with self.assertRaises(TypeError):

            evaluate_eligibility(None)

    def test_35_exclusion_reason(self):

        result = self.evaluate(
            date_of_birth=date(2026, 12, 20)
        )

        self.assertIn(
            "OUTSIDE_ADULT_DEMO_AGE",
            result.news2.reasons,
        )


if __name__ == "__main__":
    unittest.main()
