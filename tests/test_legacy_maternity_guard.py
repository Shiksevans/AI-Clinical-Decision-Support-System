
"""Generic ward restrictions for legacy maternity measurements."""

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
    EXISTING_FETAL_CODES,
    EXISTING_MATERNAL_CODES,
    MATERNITY_CODES,
    MATERNITY_DEFINITIONS,
)

from app.routers.ward import (
    router,
    DEDICATED_MATERNITY_CODES,
)


class LegacyMaternityGuardTests(unittest.TestCase):

    def setUp(self):

        self.engine = sa.create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        self.addCleanup(self.engine.dispose)

        md = sa.MetaData()

        people = sa.Table(
            "patients",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("is_active", sa.Boolean()),
        )

        catalogue, self.panels, self.readings = define(md)

        md.create_all(self.engine)

        self.pid = uuid4()

        with self.engine.begin() as db:

            db.execute(catalogue.insert(), CATALOG)

            db.execute(
                people.insert().values(
                    id=self.pid,
                    is_active=True,
                )
            )

        def session():

            with Session(
                self.engine,
                expire_on_commit=False,
            ) as db:
                yield db

        app = FastAPI()

        app.include_router(router)
        app.dependency_overrides[get_db] = session

        self.client = TestClient(app)

        self.addCleanup(self.client.close)

        self.lookup = {
            row["code"]: row for row in CATALOG
        }

        self.legacy = (
            EXISTING_FETAL_CODES
            | EXISTING_MATERNAL_CODES
        )

    def row(self, code):

        definition = self.lookup[code]

        result = {
            "code": code,
            "revision": 1,
            "unit": definition["unit"],
        }

        if definition["kind"] == "number":
            result["number_value"] = 1
        else:
            result["text_value"] = "Synthetic"

        return result

    def post(self, rows, setting="Maternity"):

        return self.client.post(
            f"/patients/{self.pid}/panels",
            json={
                "recorded_by": "Synthetic reviewer",
                "setting": setting,
                "simulation_only": True,
                "readings": rows,
            },
        )

    def assert_rejected(self, rows, codes, setting="Maternity"):

        response = self.post(rows, setting)

        self.assertEqual(
            response.status_code,
            422,
            response.text,
        )

        detail = response.json()["detail"]

        self.assertIsInstance(detail, dict)

        self.assertEqual(
            sorted(detail["codes"]),
            sorted(codes),
        )

        with self.engine.connect() as db:

            for table in [self.panels, self.readings]:

                total = db.scalar(
                    sa.select(sa.func.count())
                    .select_from(table)
                )

                self.assertEqual(total, 0)

    def test_01_legacy_count(self):
        self.assertEqual(len(self.legacy), 14)

    def test_02_restricted_count(self):
        self.assertEqual(len(DEDICATED_MATERNITY_CODES), 54)

    def test_03_complete_restriction_map(self):
        self.assertEqual(
            DEDICATED_MATERNITY_CODES,
            MATERNITY_CODES,
        )

    def test_04_original_fetal_codes(self):
        for code in EXISTING_FETAL_CODES:
            with self.subTest(code=code):
                self.assert_rejected(
                    [self.row(code)],
                    [code],
                )

    def test_05_original_maternal_codes(self):
        for code in EXISTING_MATERNAL_CODES:
            with self.subTest(code=code):
                self.assert_rejected(
                    [self.row(code)],
                    [code],
                )

    def test_06_all_new_codes_remain_restricted(self):
        for definition in MATERNITY_DEFINITIONS:
            code = definition["code"]

            with self.subTest(code=code):
                self.assert_rejected(
                    [self.row(code)],
                    [code],
                )

    def test_07_fetal_reference_override(self):
        for ref in [
            "patient",
            "A",
            "B",
            "Baby A",
            "Baby B",
            str(uuid4()),
        ]:
            row = self.row("fetal_heart_rate")
            row["subject_ref"] = ref

            self.assert_rejected(
                [row],
                ["fetal_heart_rate"],
            )

    def test_08_setting_override(self):
        for setting in [
            "General ward",
            "Maternity",
            "Paediatrics",
            "Neonatal",
            "Critical care",
            "Emergency",
            "Outpatient",
            "Other",
        ]:

            self.assert_rejected(
                [self.row("maternal_pulse")],
                ["maternal_pulse"],
                setting,
            )

    def test_09_mixed_panel(self):
        self.assert_rejected(
            [
                self.row("heart_rate"),
                self.row("fetal_heart_rate"),
            ],
            ["fetal_heart_rate"],
        )

    def test_10_combined_restrictions(self):
        self.assert_rejected(
            [
                self.row("maternal_pulse"),
                self.row("fhr_baseline"),
                self.row("fetal_movement"),
            ],
            [
                "maternal_pulse",
                "fhr_baseline",
                "fetal_movement",
            ],
        )

    def test_11_missing_value_override(self):
        for code in self.legacy:

            self.assert_rejected(
                [{
                    "code": code,
                    "unit": self.lookup[code]["unit"],
                    "revision": 1,
                    "missing_reason": "Not measured",
                }],
                [code],
            )

    def test_12_standard_recording(self):
        response = self.post(
            [self.row("heart_rate")],
            "General ward",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

    def test_13_legacy_detail_visibility(self):
        for code in self.legacy:

            response = self.client.get(
                f"/measurements/{code}"
            )

            self.assertEqual(response.status_code, 200)

            data = response.json()

            self.assertEqual(data["code"], code)
            self.assertFalse(data["ward_recordable"])

    def test_14_generic_detail_visibility(self):
        for code in [
            "heart_rate",
            "respiratory_rate",
            "body_temperature",
            "oxygen_saturation",
            "birth_weight",
            "neonatal_weight",
        ]:

            response = self.client.get(
                f"/measurements/{code}"
            )

            self.assertEqual(response.status_code, 200)
            self.assertTrue(
                response.json()["ward_recordable"]
            )

    def test_15_all_legacy_codes_together(self):
        self.assert_rejected(
            [
                self.row(code)
                for code in sorted(self.legacy)
            ],
            list(self.legacy),
        )

    def test_16_catalogue_recording_distribution(self):
        rows = []
        page = 1

        while True:

            response = self.client.get(
                f"/measurements/?page={page}&limit=100"
            )

            self.assertEqual(response.status_code, 200)

            data = response.json()

            rows.extend(data["items"])

            if not data["has_next"]:
                break

            page += 1

            self.assertLess(page, 100)

        restricted = {
            row["code"]
            for row in rows
            if not row["ward_recordable"]
        }

        allowed = {
            row["code"]
            for row in rows
            if row["ward_recordable"]
        }

        self.assertEqual(
            restricted,
            set(MATERNITY_CODES),
        )

        self.assertTrue(
            allowed.isdisjoint(restricted)
        )

        self.assertEqual(
            len(allowed),
            len({row["code"] for row in CATALOG})
            - len(MATERNITY_CODES),
        )

    def test_17_catalogue_search(self):
        response = self.client.get(
            "/measurements/search?q=fetal_heart_rate"
        )

        self.assertEqual(response.status_code, 200)

        matches = [
            row for row in response.json()["items"]
            if row["code"] == "fetal_heart_rate"
        ]

        self.assertEqual(len(matches), 1)

        self.assertFalse(
            matches[0]["ward_recordable"]
        )

    def test_18_restricted_revision_override(self):
        row = self.row("fetal_heart_rate")
        row["revision"] = 999999

        self.assert_rejected(
            [row],
            ["fetal_heart_rate"],
        )

    def test_19_restricted_unit_override(self):
        row = self.row("maternal_pulse")
        row["unit"] = "kg"

        self.assert_rejected(
            [row],
            ["maternal_pulse"],
        )

    def test_20_regular_and_maternity_separation(self):
        self.assertNotIn(
            "heart_rate",
            DEDICATED_MATERNITY_CODES,
        )

        self.assertIn(
            "fetal_heart_rate",
            DEDICATED_MATERNITY_CODES,
        )

        self.assertIn(
            "maternal_pulse",
            DEDICATED_MATERNITY_CODES,
        )
