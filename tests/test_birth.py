from datetime import time
from uuid import uuid4
import unittest
import sqlalchemy as sa

from app.models import BirthDetails


class BirthTests(unittest.TestCase):

    def setUp(self):
        engine = sa.create_engine("sqlite://")
        self.addCleanup(engine.dispose)

        self.db = engine.connect()
        self.addCleanup(self.db.close)

        self.db.exec_driver_sql(
            "PRAGMA foreign_keys=ON"
        )

        md = sa.MetaData()

        patients = sa.Table(
            "patients",
            md,
            sa.Column(
                "id",
                sa.Uuid,
                primary_key=True,
            ),
        )

        self.table = BirthDetails.__table__.to_metadata(md)
        md.create_all(self.db)

        self.pid = uuid4()

        self.db.execute(
            patients.insert().values(id=self.pid)
        )

    def save(self, **values):
        self.db.execute(
            self.table.insert().values(
                patient_id=self.pid,
                **values,
            )
        )

    def test_unknown(self):
        self.assertIsNone(
            self.db.scalar(self.table.select())
        )

    def test_midnight(self):
        self.save(
            local_birth_time=time(0),
            utc_offset_minutes=180,
        )

        row = self.db.execute(
            self.table.select()
        ).one()

        self.assertEqual(
            row.local_birth_time,
            time(0),
        )

        self.assertIsNone(
            row.gestational_age_days
        )

    def test_days_only(self):
        self.save(gestational_age_days=245)

        self.assertIsNone(
            self.db.execute(
                self.table.select()
            ).one().local_birth_time
        )

    def test_invalid(self):
        cases = [
            {},
            dict(gestational_age_days=-1),
            dict(
                gestational_age_days=245,
                utc_offset_minutes=0,
            ),
            dict(
                local_birth_time=time(1),
                utc_offset_minutes=841,
            ),
        ]

        for data in cases:
            with self.assertRaises(
                sa.exc.IntegrityError
            ):
                self.save(**data)

    def test_duplicate(self):
        self.save(local_birth_time=time(1))

        with self.assertRaises(
            sa.exc.IntegrityError
        ):
            self.save(gestational_age_days=245)

    def test_orphan(self):
        self.pid = uuid4()

        with self.assertRaises(
            sa.exc.IntegrityError
        ):
            self.save(gestational_age_days=245)
