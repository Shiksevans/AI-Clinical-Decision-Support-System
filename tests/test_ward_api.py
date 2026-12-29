"""Isolated API tests. No access to live records."""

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
from app.routers.ward import router


def engine_for_tests():
    return sa.create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )


class WardApiTests(unittest.TestCase):
    def setUp(self):
        engine = engine_for_tests()
        self.addCleanup(engine.dispose)
        md = sa.MetaData()
        people = sa.Table(
            "patients",
            md,
            sa.Column("id", sa.Uuid, primary_key=True),
            sa.Column("is_active", sa.Boolean),
        )
        catalog, panels, readings = define(md)
        self.legacy_engine = engine
        self.legacy_panels = panels
        self.legacy_readings = readings
        md.create_all(engine)
        self.pid = uuid4()
        self.other = uuid4()
        with engine.begin() as c:
            c.execute(catalog.insert(), CATALOG)
            c.execute(
                people.insert(),
                [
                    dict(id=self.pid, is_active=True),
                    dict(id=self.other, is_active=False),
                ],
            )

        def session():
            with Session(engine, autoflush=False, expire_on_commit=False) as db:
                yield db

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.url = f"/patients/{self.pid}"
        self.r = dict(code="birth_weight", unit="g", number_value=3100)

    def post(self, *rows, pid=None, **changes):
        body = dict(
            simulation_only=True,
            recorded_by="Demo",
            setting="Test",
            readings=list(rows),
        )
        return self.client.post(
            f"/patients/{pid or self.pid}/panels", json=body | changes
        )

    def get(self, path):
        result = self.client.get(path)
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    def test_catalog(self):
        self.assertEqual(self.get("/measurements/")["total"], len(CATALOG))

    def test_categories(self):
        self.assertEqual(
            sum(c["count"] for c in self.get("/measurements/categories")), len(CATALOG)
        )

    def test_search(self):
        self.assertEqual(
            self.get("/measurements/search?q=BIRTH_WEIGHT")["items"][0]["unit"], "g"
        )

    def test_blank(self):
        self.assertEqual(self.client.get("/measurements/search?q=%20").status_code, 422)

    def test_detail(self):
        self.assertEqual(self.get("/measurements/mobility")["kind"], "text")

    def test_group(self):
        response = self.post(
            self.r, dict(code="mobility", unit="-", text_value="assisted")
        )
        self.assertEqual(response.status_code, 201, response.text)
        saved = self.get("/panels/" + response.json()["id"])
        self.assertEqual(len(saved["readings"]), 2)

    def test_missing(self):
        self.assertEqual(
            self.post(
                dict(code="birth_weight", unit="g", missing_reason="unavailable")
            ).status_code,
            201,
        )
        point = self.get(self.url + "/readings/birth_weight/trends")["points"][0]
        self.assertIsNone(point["number_value"])

    def test_zero(self):
        self.post(self.r | dict(number_value=0))
        self.assertEqual(
            float(
                self.get(self.url + "/readings/birth_weight")["readings"][0][
                    "number_value"
                ]
            ),
            0,
        )

    def test_bad_panel(self):
        for changes in [
            dict(unit="kg"),
            dict(revision=2),
            dict(code="garbage"),
            dict(code="mobility", unit="-"),
        ]:
            self.assertEqual(self.post(self.r, self.r | changes).status_code, 422)
        self.assertEqual(self.get(self.url + "/panels")["total"], 0)

    def test_ambiguous(self):
        self.assertEqual(
            self.post(self.r | dict(missing_reason="unknown")).status_code, 422
        )

    def test_inactive(self):
        self.assertEqual(self.post(self.r, pid=self.other).status_code, 409)

    def test_unknown(self):
        self.assertEqual(self.post(self.r, pid=uuid4()).status_code, 404)

    def test_simulation(self):
        self.assertEqual(self.post(self.r, simulation_only=False).status_code, 422)

    def test_time(self):
        for time in ["2100-01-01T10:00:00Z", "2020-01-01T10:00:00"]:
            self.assertEqual(self.post(self.r, observed_at=time).status_code, 422)

    def test_numeric_only(self):
        self.assertEqual(
            self.client.get(self.url + "/readings/mobility/trends").status_code, 422
        )

    def test_subjects(self):
        # Legacy observations remain readable.
        # New generic fetal submissions are prohibited.
        from datetime import datetime, timezone

        panel_id = uuid4()

        with self.legacy_engine.begin() as db:

            db.execute(
                self.legacy_panels.insert().values(
                    id=panel_id,
                    patient_id=self.pid,
                    observed_at=datetime.now(timezone.utc),
                    recorded_by="Historical fixture",
                    setting="Maternity",
                    simulation_only=True,
                    context={},
                )
            )

            for ref, value in [("A", 120), ("B", 130)]:

                db.execute(
                    self.legacy_readings.insert().values(
                        id=uuid4(),
                        panel_id=panel_id,
                        code="fetal_heart_rate",
                        revision=1,
                        kind="number",
                        unit="/min",
                        number_value=value,
                        subject_ref=ref,
                    )
                )

        path = self.url + "/readings/fetal_heart_rate/trends"

        self.assertEqual(self.get(path)["total"], 0)

        self.assertEqual(
            self.get(path + "?subject_ref=A")["total"],
            1,
        )

        self.assertEqual(
            self.get(path + "?subject_ref=B")["total"],
            1,
        )

        response = self.post(
            dict(
                code="fetal_heart_rate",
                unit="/min",
                number_value=140,
                subject_ref="A",
            )
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            self.get(path + "?subject_ref=A")["total"],
            1,
        )

    def test_pagination(self):
        self.post(self.r)
        self.post(self.r)
        self.assertTrue(self.get(self.url + "/panels?limit=1")["has_next"])
        self.assertEqual(self.get(f"/patients/{self.other}/panels")["total"], 0)

    def test_order(self):
        for day in [2, 1]:
            self.post(
                self.r | dict(number_value=day), observed_at=f"2021-01-0{day}T09:00:00Z"
            )
        self.assertEqual(
            [
                int(x["number_value"])
                for x in self.get(self.url + "/readings/birth_weight/trends")["points"]
            ],
            [1, 2],
        )
