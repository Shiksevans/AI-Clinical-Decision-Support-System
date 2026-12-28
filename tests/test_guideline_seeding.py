import unittest

from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.models import ClinicalGuideline

from app.seeds.clinical_guidelines import (
    GUIDELINES,
    seed_guidelines,
)


class GuidelineSeedingTests(unittest.TestCase):

    def setUp(self):

        self.connection = engine.connect()
        self.addCleanup(self.connection.close)

        self.transaction = self.connection.begin()
        self.addCleanup(self.transaction.rollback)

        self.db = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
        )

        self.addCleanup(self.db.close)

        # Unique codes prevent interference with
        # existing clinical reference records.

        prefix = uuid4().hex[:10].upper()

        self.records = [
            {
                **item,
                "guideline_code": (
                    f"TEST-{prefix}-{index}"
                ),
            }
            for index, item in enumerate(GUIDELINES)
        ]

        self.codes = [
            item["guideline_code"]
            for item in self.records
        ]

    def run_seeding(self):

        with patch(
            "app.seeds.clinical_guidelines.GUIDELINES",
            self.records,
        ):

            with redirect_stdout(StringIO()):

                return seed_guidelines(self.db)

    def get_records(self):

        statement = (
            select(ClinicalGuideline)
            .where(
                ClinicalGuideline.guideline_code.in_(
                    self.codes
                )
            )
        )

        return list(
            self.db.scalars(statement).all()
        )

    # 1. Verify reference collection
    def test_reference_collection(self):

        codes = {
            item["guideline_code"]
            for item in GUIDELINES
        }

        expected_codes = {
            "RCP-NEWS2",
            "NICE-CG50",
            "WHO-HTN",
            "WHO-BEC",
            "KE-MOH-CG3",
        }

        self.assertTrue(
            expected_codes.issubset(codes)
        )

        for item in GUIDELINES:

            self.assertTrue(
                item["source_url"].startswith("https://")
            )

            self.assertTrue(item["title"])
            self.assertTrue(item["organization"])
            self.assertTrue(item["version"])

    # 2. Verify initial seeding
    def test_initial_seeding(self):

        result = self.run_seeding()

        self.assertEqual(
            result["inserted"],
            len(self.records),
        )

        self.assertEqual(
            result["skipped"],
            0,
        )

        self.assertEqual(
            len(self.get_records()),
            len(self.records),
        )

    # 3. Verify duplicate prevention
    def test_repeated_seeding(self):

        self.run_seeding()

        result = self.run_seeding()

        self.assertEqual(result["inserted"], 0)

        self.assertEqual(
            result["skipped"],
            len(self.records),
        )

        self.assertEqual(
            len(self.get_records()),
            len(self.records),
        )

    # 4. Verify default draft status
    def test_seeded_guidelines_are_drafts(self):

        self.run_seeding()

        records = self.get_records()

        self.assertGreater(len(records), 0)

        for guideline in records:

            self.assertEqual(
                guideline.status,
                "DRAFT",
            )

            self.assertFalse(
                guideline.is_active
            )

    # 5. Preserve existing guideline modifications
    def test_existing_records_preserved(self):

        self.run_seeding()

        guideline = self.get_records()[0]

        original_id = guideline.id

        guideline.summary = (
            "Existing manually reviewed test content."
        )

        self.db.flush()

        self.run_seeding()

        self.db.expire_all()

        saved = self.db.get(
            ClinicalGuideline,
            original_id,
        )

        self.assertEqual(
            saved.summary,
            "Existing manually reviewed test content.",
        )


if __name__ == "__main__":
    unittest.main()