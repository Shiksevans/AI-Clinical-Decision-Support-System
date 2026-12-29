
import unittest
import sqlalchemy as sa

from sqlalchemy.orm import Session

from app.schemas.patient import (
    PatientCreate,
    PatientResponse,
)

from app.services.patient import (
    create_patient,
    get_patient_by_id,
)

from app.models.patient import Patient
from app.models.birth import BirthDetails


class BirthRegistrationTests(unittest.TestCase):

    def setUp(self):

        engine = sa.create_engine("sqlite://")

        self.addCleanup(engine.dispose)

        Patient.__table__.create(engine)
        BirthDetails.__table__.create(engine)

        self.db = Session(
            engine,
            expire_on_commit=False,
        )

        self.addCleanup(self.db.close)

    def data(self, **kwargs):

        return PatientCreate(
            first_name="Demo",
            last_name="Test",
            sex="Unknown",
            date_of_birth="2024-01-01",
            **kwargs,
        )

    def test_original(self):

        patient = create_patient(
            self.db,
            self.data(),
        )

        self.assertIsNone(
            self.db.get(
                BirthDetails,
                patient.id,
            )
        )

        self.assertIsNone(
            patient.age_details[
                "chronological"
            ]["hours"]
        )

    def test_round_trip(self):

        patient = create_patient(
            self.db,
            self.data(
                local_birth_time="00:00",
                utc_offset_minutes=180,
                gestational_age_days=224,
            ),
        )

        key = patient.id

        self.db.expunge_all()

        patient = get_patient_by_id(
            self.db,
            key,
        )

        info = PatientResponse.model_validate(
            patient
        ).model_dump(
            mode="json"
        )["age_details"]

        self.assertEqual(
            info["gestation"]["weeks"],
            32,
        )

        self.assertEqual(
            info["utc_offset_minutes"],
            180,
        )

        self.assertTrue(
            info["local_birth_time"].startswith("00:00")
        )

    def test_gestation_only(self):

        patient = create_patient(
            self.db,
            self.data(
                gestational_age_days=240,
            ),
        )

        self.assertIsNone(
            patient.age_details["corrected"]
        )

    def test_invalid(self):

        cases = [
            dict(utc_offset_minutes=0),
            dict(local_birth_time="12:00"),
            dict(gestational_age_days=315),
            dict(gestational_age_days=True),
        ]

        for values in cases:
            with self.assertRaises(ValueError):
                self.data(**values)

    def test_rollback(self):

        self.db.execute(
            sa.text(
                "CREATE TRIGGER reject_birth "
                "BEFORE INSERT ON birth_details "
                "BEGIN SELECT RAISE(ABORT, 'fixture'); END"
            )
        )

        self.db.commit()

        with self.assertRaises(sa.exc.IntegrityError):
            create_patient(
                self.db,
                self.data(
                    gestational_age_days=224,
                ),
            )

        self.assertIsNone(
            self.db.scalar(
                sa.select(Patient.id)
            )
        )
