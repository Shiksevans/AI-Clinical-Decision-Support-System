import unittest

from datetime import date, timedelta
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import ClinicalGuideline


class ClinicalGuidelineTests(unittest.TestCase):

    def setUp(self):

        self.db = SessionLocal()

        self.addCleanup(self.db.close)
        self.addCleanup(self.db.rollback)

        self.today = date.today()

        self.guideline_code = (
            f"TEST-{uuid4().hex[:12].upper()}"
        )

    def create_guideline(self, **overrides):

        data = {
            "guideline_code": self.guideline_code,

            "title": "Synthetic Clinical Guideline",

            "category": "Clinical Monitoring",

            "version": "1.0",

            "organization": "WardLight Test Organization",

            "summary": (
                "Synthetic reference for automated "
                "database integrity testing."
            ),

            "applicability": (
                "Synthetic demonstration scenarios only."
            ),

            "limitations": (
                "Not intended for clinical use."
            ),

            "source_url": (
                "https://example.org/testing/guideline"
            ),

            "publication_date": (
                self.today - timedelta(days=365)
            ),

            "last_reviewed": (
                self.today - timedelta(days=30)
            ),

            "next_review_date": (
                self.today + timedelta(days=300)
            ),
        }

        data.update(overrides)

        guideline = ClinicalGuideline(**data)

        self.db.add(guideline)
        self.db.flush()
        self.db.refresh(guideline)

        return guideline

    def assert_constraint_violation(self, **overrides):

        with self.assertRaises(IntegrityError) as error:

            self.create_guideline(**overrides)

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23514",
        )

    # 1. Create a guideline successfully
    def test_guideline_creation(self):

        guideline = self.create_guideline()

        self.assertEqual(
            guideline.guideline_code,
            self.guideline_code,
        )

        self.assertEqual(
            guideline.title,
            "Synthetic Clinical Guideline",
        )

        self.assertIsInstance(guideline.id, UUID)

        self.assertIsNotNone(guideline.created_at)
        self.assertIsNotNone(guideline.updated_at)

    # 2. Verify default draft status
    def test_default_draft_status(self):

        guideline = self.create_guideline()

        self.assertEqual(
            guideline.status,
            "DRAFT",
        )

        self.assertFalse(guideline.is_active)
        self.assertFalse(guideline.is_current)

    # 3. Verify active guideline
    def test_active_guideline(self):

        guideline = self.create_guideline(
            status="ACTIVE"
        )

        self.assertTrue(guideline.is_active)
        self.assertTrue(guideline.is_current)
        self.assertFalse(guideline.is_retired)

    # 4. Verify retired guideline
    def test_retired_guideline(self):

        guideline = self.create_guideline(
            status="RETIRED"
        )

        self.assertTrue(guideline.is_retired)
        self.assertFalse(guideline.is_active)
        self.assertFalse(guideline.is_current)

    # 5. Verify overdue review detection
    def test_overdue_review(self):

        guideline = self.create_guideline(
            status="ACTIVE",
            last_reviewed=(
                self.today - timedelta(days=100)
            ),
            next_review_date=(
                self.today - timedelta(days=1)
            ),
        )

        self.assertTrue(guideline.is_review_due)
        self.assertFalse(guideline.is_current)

    # 6. Prevent duplicate guideline versions
    def test_duplicate_version(self):

        self.create_guideline()

        with self.assertRaises(IntegrityError) as error:

            self.create_guideline()

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23505",
        )

    # 7. Allow different guideline versions
    def test_different_versions(self):

        first = self.create_guideline(
            version="1.0"
        )

        second = self.create_guideline(
            version="2.0"
        )

        self.assertNotEqual(first.id, second.id)

        self.assertNotEqual(
            first.version,
            second.version,
        )

    # 8. Prevent simultaneous active versions
    def test_multiple_active_versions(self):

        self.create_guideline(
            version="1.0",
            status="ACTIVE",
        )

        with self.assertRaises(IntegrityError) as error:

            self.create_guideline(
                version="2.0",
                status="ACTIVE",
            )

        self.assertEqual(
            error.exception.orig.sqlstate,
            "23505",
        )

    # 9. Allow replacement of retired version
    def test_replace_active_version(self):

        first = self.create_guideline(
            version="1.0",
            status="ACTIVE",
        )

        first.status = "RETIRED"

        self.db.flush()

        second = self.create_guideline(
            version="2.0",
            status="ACTIVE",
        )

        self.assertTrue(first.is_retired)
        self.assertTrue(second.is_active)

    # 10. Reject invalid status
    def test_invalid_status(self):

        self.assert_constraint_violation(
            status="INVALID"
        )

    # 11. Reject insecure source URL
    def test_invalid_source_url(self):

        self.assert_constraint_violation(
            source_url="http://example.org/guideline"
        )

    # 12. Reject review before publication
    def test_review_before_publication(self):

        self.assert_constraint_violation(
            publication_date=self.today,
            last_reviewed=(
                self.today - timedelta(days=10)
            ),
        )

    # 13. Reject invalid next review date
    def test_invalid_next_review_date(self):

        self.assert_constraint_violation(
            last_reviewed=self.today,
            next_review_date=(
                self.today - timedelta(days=1)
            ),
        )

    # 14. Reject active guideline without review
    def test_active_without_review(self):

        self.assert_constraint_violation(
            status="ACTIVE",
            last_reviewed=None,
        )

    # 15. Reject active guideline without review schedule
    def test_active_without_next_review(self):

        self.assert_constraint_violation(
            status="ACTIVE",
            next_review_date=None,
        )

    # 16. Reject empty guideline code
    def test_empty_guideline_code(self):

        self.assert_constraint_violation(
            guideline_code="   "
        )

    # 17. Reject empty title
    def test_empty_title(self):

        self.assert_constraint_violation(
            title=""
        )

    # 18. Reject empty organization
    def test_empty_organization(self):

        self.assert_constraint_violation(
            organization="   "
        )

    # 19. Reject empty summary
    def test_empty_summary(self):

        self.assert_constraint_violation(
            summary=""
        )

    # 20. Reject empty applicability information
    def test_empty_applicability(self):

        self.assert_constraint_violation(
            applicability="   "
        )


if __name__ == "__main__":
    unittest.main()