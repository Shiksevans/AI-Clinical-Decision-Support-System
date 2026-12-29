
"""Maternity recording identity and historical eligibility tests."""

import unittest

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from pydantic import ValidationError

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.schemas.maternity_observation import (
    MaternityPanelInput,
)

from app.services.maternity_measurement_eligibility import (
    MaternityMeasurementError,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingError,
    check_patient,
    check_episode,
    check_fetus,
    facility_day,
    validate_recording,
)


UTC = timezone.utc
EAT = timezone(timedelta(hours=3))


class MaternityRecordingEligibilityTests(unittest.TestCase):

    def setUp(self):

        self.engine = sa.create_engine("sqlite://")

        self.addCleanup(self.engine.dispose)

        md = sa.MetaData()

        self.patients = sa.Table(
            "patients",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("is_active", sa.Boolean()),
            sa.Column("date_of_birth", sa.Date()),
        )

        self.episodes = sa.Table(
            "pregnancy_episodes",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("patient_id", sa.Uuid()),
            sa.Column("status", sa.String(30)),
            sa.Column("simulation_only", sa.Boolean()),
            sa.Column("last_menstrual_period", sa.Date()),
            sa.Column("pregnancy_end_date", sa.Date()),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
            ),
        )

        self.fetuses = sa.Table(
            "pregnancy_fetuses",
            md,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("pregnancy_id", sa.Uuid()),
            sa.Column("status", sa.String(30)),
            sa.Column("simulation_only", sa.Boolean()),
            sa.Column("identified_on", sa.Date()),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
            ),
        )

        md.create_all(self.engine)

        self.pid = uuid4()
        self.other_pid = uuid4()

        self.eid = uuid4()
        self.other_eid = uuid4()

        self.a = uuid4()
        self.b = uuid4()
        self.other_baby = uuid4()

        self.observed = datetime(
            2024, 9, 15, 12, 0,
            tzinfo=UTC,
        )

        self.day = date(2024, 9, 15)

        self.patient = {
            "id": self.pid,
            "is_active": True,
            "date_of_birth": date(1994, 5, 10),
        }

        self.episode = {
            "id": self.eid,
            "patient_id": self.pid,
            "status": "active",
            "simulation_only": True,
            "last_menstrual_period": date(2024, 6, 1),
            "pregnancy_end_date": None,
            "created_at": datetime(
                2024, 8, 1,
                tzinfo=UTC,
            ),
        }

        self.fetus = {
            "id": self.a,
            "pregnancy_id": self.eid,
            "status": "active",
            "simulation_only": True,
            "identified_on": date(2024, 9, 7),
            "created_at": datetime(
                2024, 9, 7,
                tzinfo=UTC,
            ),
        }

        with self.engine.begin() as db:

            db.execute(
                self.patients.insert(),
                [
                    self.patient,
                    self.patient | {"id": self.other_pid},
                ],
            )

            db.execute(
                self.episodes.insert(),
                [
                    self.episode,
                    self.episode | {
                        "id": self.other_eid,
                        "patient_id": self.other_pid,
                    },
                ],
            )

            db.execute(
                self.fetuses.insert(),
                [
                    self.fetus,
                    self.fetus | {"id": self.b},
                    self.fetus | {
                        "id": self.other_baby,
                        "pregnancy_id": self.other_eid,
                    },
                ],
            )

        self.db = Session(
            self.engine,
            expire_on_commit=False,
        )

        self.addCleanup(self.db.close)

    def panel(self, **changes):

        values = {
            "simulation_only": True,
            "subject_type": "fetal",
            "fetus_id": self.a,
            "recorded_by": "Synthetic reviewer",
            "setting": "Maternity",
            "observed_at": self.observed,
            "readings": [
                {
                    "code": "fetal_heart_rate",
                    "unit": "/min",
                    "number_value": 140,
                }
            ],
        }

        values.update(changes)

        return MaternityPanelInput(**values)

    def maternal(self):

        return self.panel(
            subject_type="maternal",
            fetus_id=None,
            readings=[
                {
                    "code": "maternal_pulse",
                    "unit": "/min",
                    "number_value": 82,
                }
            ],
        )

    def validate(self, panel=None):

        return validate_recording(
            self.db,
            self.pid,
            self.eid,
            panel or self.panel(),
        )

    def reject(self, reason, action):

        with self.assertRaises(
            MaternityRecordingError
        ) as caught:
            action()

        self.assertEqual(
            caught.exception.reason,
            reason,
        )

        return caught.exception

    def episode_check(self, **changes):

        return check_episode(
            self.episode | changes,
            self.pid,
            self.observed,
            self.day,
        )

    def fetus_check(self, **changes):

        return check_fetus(
            self.fetus | changes,
            self.eid,
            self.a,
            self.observed,
            self.day,
        )

    def test_01_active_maternal_panel(self):
        result = self.validate(self.maternal())
        self.assertEqual(result.subject_type, "maternal")
        self.assertIsNone(result.fetus_id)

    def test_02_active_fetal_panel(self):
        result = self.validate()
        self.assertEqual(result.fetus_id, self.a)

    def test_03_second_twin(self):
        result = self.validate(self.panel(fetus_id=self.b))
        self.assertEqual(result.fetus_id, self.b)

    def test_04_twin_independence(self):
        a = self.validate()
        b = self.validate(self.panel(fetus_id=self.b))
        self.assertNotEqual(a.fetus_id, b.fetus_id)

    def test_05_unknown_patient(self):
        self.reject(
            "PATIENT_NOT_FOUND",
            lambda: validate_recording(
                self.db,
                uuid4(),
                self.eid,
                self.panel(),
            ),
        )

    def test_06_wrong_patient(self):
        self.reject(
            "PREGNANCY_NOT_FOUND",
            lambda: validate_recording(
                self.db,
                self.other_pid,
                self.eid,
                self.panel(),
            ),
        )

    def test_07_unknown_episode(self):
        self.reject(
            "PREGNANCY_NOT_FOUND",
            lambda: validate_recording(
                self.db,
                self.pid,
                uuid4(),
                self.panel(),
            ),
        )

    def test_08_other_episode(self):
        self.reject(
            "PREGNANCY_NOT_FOUND",
            lambda: validate_recording(
                self.db,
                self.pid,
                self.other_eid,
                self.panel(),
            ),
        )

    def test_09_unknown_fetus(self):
        self.reject(
            "FETUS_NOT_FOUND",
            lambda: self.validate(
                self.panel(fetus_id=uuid4())
            ),
        )

    def test_10_cross_pregnancy_fetus(self):
        self.reject(
            "FETUS_NOT_FOUND",
            lambda: self.validate(
                self.panel(fetus_id=self.other_baby)
            ),
        )

    def test_11_inactive_patient(self):
        self.db.execute(
            self.patients.update()
            .where(self.patients.c.id == self.pid)
            .values(is_active=False)
        )

        self.reject(
            "PATIENT_INACTIVE",
            self.validate,
        )

    def test_12_missing_birth_date(self):
        self.reject(
            "PATIENT_BIRTH_DATE_UNAVAILABLE",
            lambda: check_patient(
                self.patient | {"date_of_birth": None},
                self.day,
            ),
        )

    def test_13_before_birth(self):
        self.reject(
            "OBSERVATION_BEFORE_BIRTH",
            lambda: check_patient(
                self.patient,
                date(1990, 1, 1),
            ),
        )

    def test_14_completed_pregnancy(self):
        self.reject(
            "PREGNANCY_NOT_ACTIVE",
            lambda: self.episode_check(status="completed"),
        )

    def test_15_closed_pregnancy(self):
        self.reject(
            "PREGNANCY_NOT_ACTIVE",
            lambda: self.episode_check(status="closed"),
        )

    def test_16_erroneous_pregnancy(self):
        self.reject(
            "PREGNANCY_NOT_ACTIVE",
            lambda: self.episode_check(status="entered_in_error"),
        )

    def test_17_unknown_pregnancy_status(self):
        self.reject(
            "PREGNANCY_NOT_ACTIVE",
            lambda: self.episode_check(status="unknown"),
        )

    def test_18_non_simulation_pregnancy(self):
        self.reject(
            "PREGNANCY_NOT_SIMULATION",
            lambda: self.episode_check(simulation_only=False),
        )

    def test_19_active_pregnancy_end_conflict(self):
        self.reject(
            "PREGNANCY_END_CONFLICT",
            lambda: self.episode_check(
                pregnancy_end_date=date(2024, 9, 10)
            ),
        )

    def test_20_before_pregnancy(self):
        self.reject(
            "OBSERVATION_BEFORE_PREGNANCY",
            lambda: self.validate(
                self.panel(
                    observed_at=datetime(
                        2024, 5, 20,
                        tzinfo=UTC,
                    )
                )
            ),
        )

    def test_21_lmp_boundary(self):
        self.episode_check(
            last_menstrual_period=self.day
        )

    def test_22_delivered_fetus(self):
        self.reject(
            "FETUS_NOT_ACTIVE",
            lambda: self.fetus_check(status="delivered"),
        )

    def test_23_ended_fetus(self):
        self.reject(
            "FETUS_NOT_ACTIVE",
            lambda: self.fetus_check(status="ended"),
        )

    def test_24_erroneous_fetus(self):
        self.reject(
            "FETUS_NOT_ACTIVE",
            lambda: self.fetus_check(
                status="entered_in_error"
            ),
        )

    def test_25_unknown_fetal_status(self):
        self.reject(
            "FETUS_NOT_ACTIVE",
            lambda: self.fetus_check(status="unknown"),
        )

    def test_26_non_simulation_fetus(self):
        self.reject(
            "FETUS_NOT_SIMULATION",
            lambda: self.fetus_check(simulation_only=False),
        )

    def test_27_before_fetal_identification(self):
        self.reject(
            "OBSERVATION_BEFORE_IDENTIFICATION",
            lambda: self.validate(
                self.panel(
                    observed_at=datetime(
                        2024, 9, 5,
                        tzinfo=UTC,
                    )
                )
            ),
        )

    def test_28_fetal_identification_boundary(self):
        self.fetus_check(identified_on=self.day)

    def test_29_missing_lmp_before_registration(self):
        self.reject(
            "PREGNANCY_HISTORY_UNCONFIRMED",
            lambda: self.episode_check(
                last_menstrual_period=None,
                created_at=datetime(
                    2024, 10, 1,
                    tzinfo=UTC,
                ),
            ),
        )

    def test_30_missing_lmp_after_registration(self):
        self.episode_check(
            last_menstrual_period=None
        )

    def test_31_missing_identification_before_registration(self):
        self.reject(
            "FETAL_HISTORY_UNCONFIRMED",
            lambda: self.fetus_check(
                identified_on=None,
                created_at=datetime(
                    2024, 10, 1,
                    tzinfo=UTC,
                ),
            ),
        )

    def test_32_missing_identification_after_registration(self):
        self.fetus_check(identified_on=None)

    def test_33_missing_registration_time(self):
        self.reject(
            "REGISTRATION_TIME_UNAVAILABLE",
            lambda: self.fetus_check(
                identified_on=None,
                created_at=None,
            ),
        )

    def test_34_east_africa_midnight(self):
        value = datetime(
            2024, 9, 6, 21, 0,
            tzinfo=UTC,
        )

        self.assertEqual(
            facility_day(value),
            date(2024, 9, 7),
        )

    def test_35_before_east_africa_midnight(self):
        value = datetime(
            2024, 9, 6, 20, 59, 59,
            tzinfo=UTC,
        )

        self.assertEqual(
            facility_day(value),
            date(2024, 9, 6),
        )

    def test_36_timezone_required(self):
        self.reject(
            "TIMEZONE_REQUIRED",
            lambda: facility_day(
                datetime(2024, 9, 15)
            ),
        )

    def test_37_equivalent_instants(self):
        first = self.validate()

        second = self.validate(
            self.panel(
                observed_at=self.observed.astimezone(EAT)
            )
        )

        self.assertEqual(
            first.observed_at,
            second.observed_at,
        )

        self.assertEqual(
            first.observation_date,
            second.observation_date,
        )

    def test_38_future_rejected(self):
        with self.assertRaises(ValidationError):
            self.panel(
                observed_at=(
                    datetime.now(UTC) + timedelta(days=1)
                )
            )

    def test_39_wrong_patient_id_type(self):
        self.reject(
            "INVALID_PATIENT_ID",
            lambda: validate_recording(
                self.db,
                str(self.pid),
                self.eid,
                self.panel(),
            ),
        )

    def test_40_wrong_episode_id_type(self):
        self.reject(
            "INVALID_PREGNANCY_ID",
            lambda: validate_recording(
                self.db,
                self.pid,
                str(self.eid),
                self.panel(),
            ),
        )

    def test_41_mixed_subject_measurements(self):
        with self.assertRaises(MaternityMeasurementError):
            self.validate(
                self.panel(
                    readings=[
                        {
                            "code": "maternal_pulse",
                            "unit": "/min",
                            "number_value": 82,
                        }
                    ]
                )
            )

    def test_42_no_fetal_id_on_maternal_panel(self):
        with self.assertRaises(ValidationError):
            self.panel(subject_type="maternal")

    def test_43_fetal_id_required(self):
        with self.assertRaises(ValidationError):
            self.panel(fetus_id=None)

    def test_44_measurement_preserved(self):
        result = self.validate()

        self.assertEqual(
            result.measurements[0].reading.number_value,
            140,
        )

    def test_45_transaction_remains_open(self):
        self.validate()
        self.assertTrue(self.db.in_transaction())

    def test_46_no_pending_database_writes(self):
        self.validate()
        self.assertFalse(self.db.new)
        self.assertFalse(self.db.dirty)
        self.assertFalse(self.db.deleted)

    def test_47_structured_not_found(self):
        error = self.reject(
            "FETUS_NOT_FOUND",
            lambda: self.validate(
                self.panel(fetus_id=uuid4())
            ),
        )

        self.assertEqual(error.status_code, 404)
        self.assertEqual(
            error.detail()["reason"],
            "FETUS_NOT_FOUND",
        )

    def test_48_structured_conflict(self):
        error = self.reject(
            "PREGNANCY_NOT_ACTIVE",
            lambda: self.episode_check(status="closed"),
        )

        self.assertEqual(error.status_code, 409)

    def test_49_context_identity_preserved(self):
        result = self.validate()

        self.assertEqual(result.patient_id, self.pid)
        self.assertEqual(result.pregnancy_id, self.eid)
        self.assertEqual(result.fetus_id, self.a)
        self.assertTrue(result.simulation_only)

    def test_50_fetal_status_checked_from_database(self):
        self.db.execute(
            self.fetuses.update()
            .where(self.fetuses.c.id == self.a)
            .values(status="delivered")
        )

        self.reject(
            "FETUS_NOT_ACTIVE",
            self.validate,
        )

    def test_51_episode_status_checked_from_database(self):
        self.db.execute(
            self.episodes.update()
            .where(self.episodes.c.id == self.eid)
            .values(status="completed")
        )

        self.reject(
            "PREGNANCY_NOT_ACTIVE",
            self.validate,
        )

    def test_52_other_twin_remains_eligible(self):
        self.db.execute(
            self.fetuses.update()
            .where(self.fetuses.c.id == self.a)
            .values(status="ended")
        )

        result = self.validate(
            self.panel(fetus_id=self.b)
        )

        self.assertEqual(result.fetus_id, self.b)

    def test_53_maternal_independent_of_fetal_status(self):
        self.db.execute(
            self.fetuses.update()
            .values(status="ended")
        )

        result = self.validate(self.maternal())

        self.assertEqual(
            result.subject_type,
            "maternal",
        )

    def test_54_fetal_identification_midnight_accepted(self):
        result = self.validate(
            self.panel(
                observed_at=datetime(
                    2024, 9, 6, 21, 0,
                    tzinfo=UTC,
                )
            )
        )

        self.assertEqual(
            result.observation_date,
            date(2024, 9, 7),
        )

    def test_55_fetal_identification_midnight_rejected(self):
        self.reject(
            "OBSERVATION_BEFORE_IDENTIFICATION",
            lambda: self.validate(
                self.panel(
                    observed_at=datetime(
                        2024, 9, 6, 20, 59, 59,
                        tzinfo=UTC,
                    )
                )
            ),
        )
