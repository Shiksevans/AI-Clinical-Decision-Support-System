import unittest

from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app


class GuidelineAPITests(unittest.TestCase):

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

        def override_get_db():
            yield self.db

        original_overrides = (
            app.dependency_overrides.copy()
        )

        def restore_overrides():

            app.dependency_overrides.clear()

            app.dependency_overrides.update(
                original_overrides
            )

        self.addCleanup(restore_overrides)

        app.dependency_overrides[get_db] = (
            override_get_db
        )

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.today = date.today()

        self.code = f"TEST-{uuid4().hex[:12].upper()}"

        self.category = (
            f"Monitoring-{uuid4().hex[:8]}"
        )

        self.payload = {
            "guideline_code": self.code,

            "title": "Synthetic Monitoring Guideline",

            "category": self.category,

            "version": "1.0",

            "organization": "WardLight Test Organization",

            "summary": (
                "Synthetic guideline created for "
                "automated API testing."
            ),

            "applicability": (
                "Educational demonstration scenarios."
            ),

            "limitations": (
                "Contains no clinical recommendations."
            ),

            "source_url": (
                "https://example.org/testing/guideline"
            ),

            "publication_date": (
                self.today - timedelta(days=365)
            ).isoformat(),
        }

        self.review = {
            "last_reviewed": self.today.isoformat(),

            "next_review_date": (
                self.today + timedelta(days=365)
            ).isoformat(),
        }

    def create_guideline(self, **overrides):

        payload = self.payload.copy()
        payload.update(overrides)

        response = self.client.post(
            "/guidelines/",
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        return response.json()

    def activate_guideline(self, guideline_id):

        return self.client.patch(
            f"/guidelines/{guideline_id}/activate",
            json=self.review,
        )

    # 1. Create guideline
    def test_create_guideline(self):

        data = self.create_guideline()

        self.assertEqual(
            data["guideline_code"],
            self.code,
        )

        self.assertIn("id", data)
        self.assertIn("created_at", data)

    # 2. Default draft status
    def test_default_draft_status(self):

        data = self.create_guideline()

        self.assertEqual(data["status"], "DRAFT")
        self.assertFalse(data["is_active"])
        self.assertFalse(data["is_current"])

    # 3. Duplicate prevention
    def test_duplicate_guideline(self):

        self.create_guideline()

        response = self.client.post(
            "/guidelines/",
            json=self.payload,
        )

        self.assertEqual(response.status_code, 409)

    # 4. Retrieve individual guideline
    def test_retrieve_guideline(self):

        data = self.create_guideline()

        response = self.client.get(
            f"/guidelines/{data['id']}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["id"],
            data["id"],
        )

    # 5. Handle nonexistent guideline
    def test_missing_guideline(self):

        response = self.client.get(
            f"/guidelines/{uuid4()}"
        )

        self.assertEqual(response.status_code, 404)

    # 6. Retrieve guideline list
    def test_list_guidelines(self):

        self.create_guideline()

        response = self.client.get(
            "/guidelines/"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("guidelines", data)
        self.assertGreaterEqual(data["total"], 1)

    # 7. Search by guideline code
    def test_search_guideline_code(self):

        self.create_guideline()

        response = self.client.get(
            "/guidelines/search",
            params={"q": self.code},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)

        self.assertEqual(
            data["guidelines"][0]["guideline_code"],
            self.code,
        )

    # 8. Case-insensitive searching
    def test_case_insensitive_search(self):

        self.create_guideline()

        response = self.client.get(
            "/guidelines/search",
            params={"q": self.code.lower()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

    # 9. Category filtering
    def test_category_filter(self):

        self.create_guideline()

        response = self.client.get(
            "/guidelines/",
            params={"category": self.category},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)

        self.assertEqual(
            data["guidelines"][0]["category"],
            self.category,
        )

    # 10. Retrieve categories
    def test_retrieve_categories(self):

        self.create_guideline()

        response = self.client.get(
            "/guidelines/categories"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            self.category,
            response.json()["categories"],
        )

    # 11. Activate a guideline
    def test_activate_guideline(self):

        data = self.create_guideline()

        response = self.activate_guideline(
            data["id"]
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(result["status"], "ACTIVE")
        self.assertTrue(result["is_active"])
        self.assertTrue(result["is_current"])

    # 12. Prevent duplicate activation
    def test_duplicate_activation(self):

        data = self.create_guideline()

        first = self.activate_guideline(
            data["id"]
        )

        second = self.activate_guideline(
            data["id"]
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    # 13. Retire a guideline
    def test_retire_guideline(self):

        data = self.create_guideline()

        activation = self.activate_guideline(
            data["id"]
        )

        self.assertEqual(activation.status_code, 200)

        response = self.client.patch(
            f"/guidelines/{data['id']}/retire"
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(result["status"], "RETIRED")
        self.assertTrue(result["is_retired"])
        self.assertFalse(result["is_active"])

    # 14. Prevent duplicate retirement
    def test_duplicate_retirement(self):

        data = self.create_guideline()

        url = f"/guidelines/{data['id']}/retire"

        first = self.client.patch(url)
        second = self.client.patch(url)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    # 15. Reject insecure source URLs
    def test_invalid_source_url(self):

        self.payload["source_url"] = (
            "http://example.org/insecure"
        )

        response = self.client.post(
            "/guidelines/",
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 16. Reject future publication dates
    def test_future_publication_date(self):

        self.payload["publication_date"] = (
            self.today + timedelta(days=10)
        ).isoformat()

        response = self.client.post(
            "/guidelines/",
            json=self.payload,
        )

        self.assertEqual(response.status_code, 422)

    # 17. Reject invalid review dates
    def test_invalid_review_dates(self):

        data = self.create_guideline()

        self.review["next_review_date"] = (
            self.today - timedelta(days=1)
        ).isoformat()

        response = self.activate_guideline(
            data["id"]
        )

        self.assertEqual(response.status_code, 422)

    # 18. Prevent conflicting active versions
    def test_conflicting_active_versions(self):

        first = self.create_guideline(
            version="1.0"
        )

        second = self.create_guideline(
            version="2.0"
        )

        first_response = self.activate_guideline(
            first["id"]
        )

        second_response = self.activate_guideline(
            second["id"]
        )

        self.assertEqual(
            first_response.status_code,
            200,
        )

        self.assertEqual(
            second_response.status_code,
            409,
        )

    # 19. Verify pagination
    def test_guideline_pagination(self):

        self.create_guideline(version="1.0")
        self.create_guideline(version="2.0")
        self.create_guideline(version="3.0")

        response = self.client.get(
            "/guidelines/",
            params={
                "category": self.category,
                "page": 1,
                "limit": 2,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 3)
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(len(data["guidelines"]), 2)
        self.assertTrue(data["has_next"])

    # 20. Verify review-due endpoint
    def test_review_due_endpoint(self):

        guideline = self.create_guideline()

        activation = self.activate_guideline(
            guideline["id"]
        )

        self.assertEqual(activation.status_code, 200)

        response = self.client.get(
            "/guidelines/review-due"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("guidelines", data)

        returned_ids = [
            item["id"]
            for item in data["guidelines"]
        ]

        self.assertNotIn(
            guideline["id"],
            returned_ids,
        )


if __name__ == "__main__":
    unittest.main()