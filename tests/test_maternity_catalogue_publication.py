
"""Maternity catalogue publication and generic ward protection."""

import unittest

from uuid import uuid4

import sqlalchemy as sa

from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import get_db
from app.models.ward_catalog import CATALOG
from app.models.ward_observation import define
from app.models.maternity_catalog import (
    MATERNITY_DEFINITIONS,
    PREGNANCY_CONTEXT_CODES,
)

from app.routers.ward import (
    router,
    DEDICATED_MATERNITY_CODES,
)


class MaternityPublicationTests(unittest.TestCase):

    def setUp(self):
        engine = sa.create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        self.addCleanup(engine.dispose)

        self.engine = engine

        md = sa.MetaData()

        patients = sa.Table(
            "patients",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("is_active", sa.Boolean()),
        )

        catalogue, self.panels, self.readings = define(md)

        md.create_all(engine)

        self.pid = uuid4()

        with engine.begin() as db:
            db.execute(catalogue.insert(), CATALOG)

            db.execute(
                patients.insert().values(
                    id=self.pid,
                    is_active=True,
                )
            )

        def session():
            with Session(
                engine,
                autoflush=False,
                expire_on_commit=False,
            ) as db:
                yield db

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = session

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.url = f"/patients/{self.pid}"

        self.lookup = {
            row["code"]: row
            for row in CATALOG
            if row["code"] in DEDICATED_MATERNITY_CODES
        }

    def post(self, *rows, setting="Maternity"):
        return self.client.post(
            self.url + "/panels",
            json={
                "simulation_only": True,
                "recorded_by": "Synthetic catalogue test",
                "setting": setting,
                "readings": list(rows),
            },
        )

    def get(self, path):
        response = self.client.get(path)
        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )
        return response.json()

    def row(self, code):
        definition = self.lookup[code]

        result = {
            "code": code,
            "unit": definition["unit"],
            "revision": 1,
        }

        if definition["kind"] == "number":
            result["number_value"] = 1
        else:
            result["text_value"] = "Synthetic"

        return result

    def assert_empty(self):
        with self.engine.connect() as db:
            for table in [self.panels, self.readings]:
                count = db.scalar(
                    sa.select(sa.func.count())
                    .select_from(table)
                )
                self.assertEqual(count, 0)

    def test_01_catalogue_expanded(self):
        self.assertGreaterEqual(len(CATALOG), 277)

    def test_02_unique_revisions(self):
        identities = {
            (row["code"], row["revision"])
            for row in CATALOG
        }
        self.assertEqual(len(identities), len(CATALOG))

    def test_03_dedicated_count(self):
        self.assertEqual(len(DEDICATED_MATERNITY_CODES), 54)

    def test_04_published_definitions_match(self):
        published = {
            row["code"]: row
            for row in CATALOG
        }

        for code, row in self.lookup.items():
            self.assertEqual(published[code], row)

    def test_05_catalogue_api_total(self):
        data = self.get("/measurements/")
        self.assertEqual(data["total"], len(CATALOG))

    def test_06_pagination_complete(self):
        rows = []
        page = 1

        while True:
            data = self.get(
                f"/measurements/?limit=100&page={page}"
            )
            rows.extend(data["items"])

            if not data["has_next"]:
                break

            page += 1
            self.assertLess(page, 100)

        self.assertEqual(len(rows), len(CATALOG))

        seen = {
            row["code"]
            for row in rows
        }

        self.assertTrue(
            DEDICATED_MATERNITY_CODES.issubset(seen)
        )

    def test_07_restricted_detail(self):
        data = self.get("/measurements/fhr_baseline")
        self.assertFalse(data["ward_recordable"])

    def test_08_standard_detail(self):
        data = self.get("/measurements/heart_rate")
        self.assertTrue(data["ward_recordable"])

    def test_09_search_restriction(self):
        data = self.get(
            "/measurements/search?q=fhr_baseline"
        )

        self.assertGreater(len(data["items"]), 0)

        for row in data["items"]:
            self.assertFalse(row["ward_recordable"])

    def test_10_all_dedicated_codes_rejected(self):
        for code in sorted(DEDICATED_MATERNITY_CODES):
            with self.subTest(code=code):
                response = self.post(self.row(code))

                self.assertEqual(
                    response.status_code,
                    422,
                    response.text,
                )

                detail = response.json()["detail"]

                self.assertIsInstance(detail, dict)
                self.assertEqual(detail["codes"], [code])

        self.assert_empty()

    def test_11_mixed_panel_atomic_rejection(self):
        response = self.post(
            {
                "code": "heart_rate",
                "number_value": 80,
                "unit": "/min",
            },
            self.row("fhr_baseline"),
        )

        self.assertEqual(response.status_code, 422)
        self.assert_empty()

    def test_12_textual_fetus_reference_rejected(self):
        for ref in ["A", "B", "patient", str(uuid4())]:
            row = self.row("fhr_baseline")
            row["subject_ref"] = ref

            response = self.post(row)

            self.assertEqual(response.status_code, 422)

        self.assert_empty()

    def test_13_setting_override_rejected(self):
        for setting in [
            "General ward",
            "Maternity",
            "Critical care",
            "Neonatal",
            "Paediatrics",
        ]:
            response = self.post(
                self.row("fetal_position"),
                setting=setting,
            )

            self.assertEqual(response.status_code, 422)

        self.assert_empty()

    def test_14_missing_value_bypass_rejected(self):
        response = self.post({
            "code": "estimated_fetal_weight",
            "revision": 1,
            "unit": "g",
            "missing_reason": "Not recorded",
        })

        self.assertEqual(response.status_code, 422)
        self.assert_empty()

    def test_15_standard_panel_still_works(self):
        response = self.post(
            {
                "code": "heart_rate",
                "unit": "/min",
                "number_value": 80,
            },
            setting="General ward",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

    def test_16_context_codes_restricted(self):
        for code in PREGNANCY_CONTEXT_CODES:
            response = self.post(self.row(code))
            self.assertEqual(response.status_code, 422)

        self.assert_empty()

    def test_17_category_totals(self):
        categories = self.get("/measurements/categories")

        self.assertEqual(
            sum(item["count"] for item in categories),
            len(CATALOG),
        )

    def test_18_all_flags_correct(self):
        page = 1
        restricted = set()

        while True:
            data = self.get(
                f"/measurements/?limit=100&page={page}"
            )

            for row in data["items"]:
                self.assertIsInstance(
                    row["ward_recordable"],
                    bool,
                )

                if not row["ward_recordable"]:
                    restricted.add(row["code"])

            if not data["has_next"]:
                break

            page += 1
            self.assertLess(page, 100)

        self.assertEqual(
            restricted,
            set(DEDICATED_MATERNITY_CODES),
        )
