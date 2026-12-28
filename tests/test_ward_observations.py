import unittest
from datetime import datetime, timezone
from uuid import uuid4

import sqlalchemy as sa
from app.models.ward_catalog import CATALOG
from app.models.ward_observation import define


class WardStorageTests(unittest.TestCase):
    def setUp(self):
        engine = sa.create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        self.db = engine.connect()
        self.addCleanup(self.db.close)
        self.db.exec_driver_sql("PRAGMA foreign_keys=ON")
        md = sa.MetaData()
        patients = sa.Table("patients", md, sa.Column("id", sa.Uuid, primary_key=True))
        catalog, panels, self.readings = define(md)
        md.create_all(self.db)
        self.db.execute(catalog.insert(), CATALOG)
        patient, self.panel = uuid4(), uuid4()
        self.db.execute(patients.insert().values(id=patient))
        self.db.execute(panels.insert().values(id=self.panel,patient_id=patient,
            setting="synthetic",recorded_by="fixture",observed_at=datetime.now(timezone.utc)))

    def insert(self, **changes):
        row = dict(code="birth_weight",revision=1,kind="number",unit="g",
                   panel_id=self.panel,number_value=0)
        self.db.execute(self.readings.insert().values(**(row | changes)))

    def test_zero(self):
        self.insert()
        self.assertEqual(self.db.scalar(sa.select(self.readings.c.number_value)),0)

    def test_missing(self):
        self.insert(number_value=None,missing_reason="unavailable")

    def test_unknown(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(code="unknown")

    def test_wrong_unit(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(unit="kg")

    def test_unknown_version(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(revision=2)

    def test_missing_and_value(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(missing_reason="unavailable")

    def test_empty(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(number_value=None)

    def test_text(self):
        self.insert(code="mobility",kind="text",unit="-",number_value=None,text_value="assisted")

    def test_mixed_types(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(text_value="invalid")

    def test_orphan(self):
        with self.assertRaises(sa.exc.IntegrityError):
            self.insert(panel_id=uuid4())

    def test_multiple_subjects(self):
        for ref in ("fetus-A","fetus-B"):
            self.insert(code="fetal_heart_rate",unit="/min",subject_ref=ref,number_value=125)
        self.assertEqual(self.db.scalar(sa.select(sa.func.count()).select_from(self.readings)),2)
