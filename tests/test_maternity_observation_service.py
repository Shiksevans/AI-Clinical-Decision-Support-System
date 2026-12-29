
"""Transactional maternity recording service tests."""

import unittest

from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa

from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.models import (
    MaternityPanel,
    MaternityReading,
)

from app.models.ward_catalog import CATALOG

from app.schemas.maternity_observation import (
    MaternityPanelInput,
)

from app.services.maternity_observation import (
    MaternityObservationError,
    record_maternity_observation,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingError,
)

from app.services.maternity_measurement_eligibility import (
    MaternityMeasurementError,
)


UTC = timezone.utc
EAT = timezone(timedelta(hours=3))


class MaternityObservationServiceTests(unittest.TestCase):

    def setUp(self):

        self.engine = sa.create_engine("sqlite://")

        self.addCleanup(self.engine.dispose)

        with self.engine.connect() as connection:
            connection.exec_driver_sql(
                "PRAGMA foreign_keys=ON"
            )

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
            sa.UniqueConstraint("patient_id", "id"),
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
            sa.UniqueConstraint("pregnancy_id", "id"),
        )

        self.catalogue = sa.Table(
            "ward_measurements",
            md,
            sa.Column(
                "code",
                sa.String(80),
                primary_key=True,
            ),
            sa.Column(
                "revision",
                sa.Integer(),
                primary_key=True,
            ),
            sa.Column("kind", sa.String(12)),
            sa.Column("unit", sa.String(30)),
            sa.UniqueConstraint(
                "code", "revision", "kind", "unit"
            ),
        )

        self.panels = MaternityPanel.__table__.to_metadata(md)
        self.readings = MaternityReading.__table__.to_metadata(md)

        md.create_all(self.engine)

        self.pid = uuid4()
        self.other_pid = uuid4()
        self.eid = uuid4()
        self.other_eid = uuid4()
        self.a = uuid4()
        self.b = uuid4()
        self.other_baby = uuid4()

        self.time = datetime(
            2024, 10, 10, 12, 0,
            tzinfo=EAT,
        )

        with self.engine.begin() as db:

            db.execute(
                self.patients.insert(),
                [
                    {
                        "id": pid,
                        "is_active": True,
                        "date_of_birth": date(1994, 5, 10),
                    }
                    for pid in [
                        self.pid,
                        self.other_pid,
                    ]
                ],
            )

            db.execute(
                self.episodes.insert(),
                [
                    {
                        "id": eid,
                        "patient_id": pid,
                        "status": "active",
                        "simulation_only": True,
                        "last_menstrual_period": date(2024, 6, 1),
                        "pregnancy_end_date": None,
                        "created_at": datetime(
                            2024, 7, 1,
                            tzinfo=UTC,
                        ),
                    }
                    for eid, pid in [
                        (self.eid, self.pid),
                        (self.other_eid, self.other_pid),
                    ]
                ],
            )

            db.execute(
                self.fetuses.insert(),
                [
                    {
                        "id": fid,
                        "pregnancy_id": eid,
                        "status": "active",
                        "simulation_only": True,
                        "identified_on": date(2024, 9, 7),
                        "created_at": datetime(
                            2024, 9, 7,
                            tzinfo=UTC,
                        ),
                    }
                    for fid, eid in [
                        (self.a, self.eid),
                        (self.b, self.eid),
                        (self.other_baby, self.other_eid),
                    ]
                ],
            )

            db.execute(
                self.catalogue.insert(),
                [
                    {
                        key: item[key]
                        for key in [
                            "code",
                            "revision",
                            "kind",
                            "unit",
                        ]
                    }
                    for item in CATALOG
                ],
            )

    def numeric(self, value=140):

        return {
            "code": "fetal_heart_rate",
            "unit": "/min",
            "number_value": value,
        }

    def movement(self):

        return {
            "code": "fetal_movement",
            "unit": "-",
            "text_value": "Synthetic movement",
        }

    def panel(self, **changes):

        values = {
            "simulation_only": True,
            "subject_type": "fetal",
            "fetus_id": self.a,
            "observed_at": self.time,
            "recorded_by": "Synthetic reviewer",
            "setting": "Maternity",
            "readings": [self.numeric()],
        }

        values.update(changes)

        return MaternityPanelInput.model_validate(values)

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

    def save(
        self,
        panel=None,
        request=None,
        patient=None,
        episode=None,
    ):

        with Session(self.engine) as db:

            return record_maternity_observation(
                db,
                patient_id=self.pid if patient is None else patient,
                pregnancy_id=self.eid if episode is None else episode,
                request_id=uuid4() if request is None else request,
                panel=panel or self.panel(),
            )

    def counts(self):

        with self.engine.connect() as db:

            return tuple(
                db.scalar(
                    sa.select(sa.func.count())
                    .select_from(table)
                )
                for table in [
                    self.panels,
                    self.readings,
                ]
            )

    def saved_readings(self):

        with self.engine.connect() as db:

            return db.execute(
                sa.select(self.readings)
                .order_by(self.readings.c.code)
            ).mappings().all()

    def conflict(self, original, changed):

        key = uuid4()

        self.save(original, key)

        with self.assertRaises(
            MaternityObservationError
        ) as caught:

            self.save(changed, key)

        self.assertEqual(
            caught.exception.reason,
            "REQUEST_ID_CONFLICT",
        )

        self.assertEqual(self.counts()[0], 1)

    def test_01_maternal_recording(self):
        result = self.save(self.maternal())
        self.assertTrue(result.created)
        self.assertIsNone(result.fetus_id)
        self.assertEqual(self.counts(), (1, 1))

    def test_02_fetal_recording(self):
        result = self.save()
        self.assertEqual(result.fetus_id, self.a)
        self.assertTrue(result.created)

    def test_03_second_twin(self):
        result = self.save(
            self.panel(fetus_id=self.b)
        )
        self.assertEqual(result.fetus_id, self.b)

    def test_04_twin_independence(self):
        self.save()
        self.save(
            self.panel(
                fetus_id=self.b,
                readings=[self.numeric(152)],
            )
        )

        with self.engine.connect() as db:

            rows = db.execute(
                sa.select(
                    self.panels.c.fetus_id,
                    self.readings.c.number_value,
                ).select_from(
                    self.panels.join(self.readings)
                )
            ).all()

        values = dict(rows)

        self.assertEqual(values[self.a], 140)
        self.assertEqual(values[self.b], 152)

    def test_05_multiple_measurements(self):
        result = self.save(
            self.panel(
                readings=[
                    self.numeric(),
                    self.movement(),
                ]
            )
        )

        self.assertEqual(result.reading_count, 2)
        self.assertEqual(self.counts(), (1, 2))

    def test_06_text_value_preserved(self):
        self.save(
            self.panel(readings=[self.movement()])
        )

        self.assertEqual(
            self.saved_readings()[0]["text_value"],
            "Synthetic movement",
        )

    def test_07_numeric_zero_preserved(self):
        self.save(
            self.panel(readings=[self.numeric(0)])
        )

        self.assertEqual(
            self.saved_readings()[0]["number_value"],
            0,
        )

    def test_08_decimal_preserved(self):
        self.save(
            self.panel(
                readings=[
                    {
                        "code": "fetal_femur_length",
                        "unit": "mm",
                        "number_value": "45.75",
                    }
                ]
            )
        )

        self.assertEqual(
            self.saved_readings()[0]["number_value"],
            Decimal("45.75"),
        )

    def test_09_missing_reason_preserved(self):
        self.save(
            self.panel(
                readings=[
                    {
                        "code": "fetal_heart_rate",
                        "unit": "/min",
                        "missing_reason": "Not measured",
                    }
                ]
            )
        )

        row = self.saved_readings()[0]

        self.assertIsNone(row["number_value"])
        self.assertEqual(
            row["missing_reason"],
            "Not measured",
        )

    def test_10_unit_revision_kind_preserved(self):
        self.save()

        row = self.saved_readings()[0]

        self.assertEqual(row["unit"], "/min")
        self.assertEqual(row["revision"], 1)
        self.assertEqual(row["kind"], "number")

    def test_11_method_preserved(self):
        self.save(
            self.panel(
                readings=[
                    self.numeric() | {
                        "method": "Synthetic method",
                    }
                ]
            )
        )

        self.assertEqual(
            self.saved_readings()[0]["method"],
            "Synthetic method",
        )

    def test_12_device_preserved(self):
        self.save(
            self.panel(
                readings=[
                    self.numeric() | {
                        "device": "Demo device",
                    }
                ]
            )
        )

        self.assertEqual(
            self.saved_readings()[0]["device"],
            "Demo device",
        )

    def test_13_body_site_preserved(self):
        self.save(
            self.panel(
                readings=[
                    self.numeric() | {
                        "body_site": "Synthetic site",
                    }
                ]
            )
        )

        self.assertEqual(
            self.saved_readings()[0]["body_site"],
            "Synthetic site",
        )

    def test_14_reading_notes_preserved(self):
        self.save(
            self.panel(
                readings=[
                    self.numeric() | {
                        "notes": "Synthetic reading note",
                    }
                ]
            )
        )

        self.assertEqual(
            self.saved_readings()[0]["notes"],
            "Synthetic reading note",
        )

    def test_15_panel_metadata_preserved(self):
        self.save(
            self.panel(notes="Synthetic panel note")
        )

        with self.engine.connect() as db:

            result = db.execute(
                sa.select(self.panels)
            ).mappings().one()

        self.assertEqual(
            result["notes"],
            "Synthetic panel note",
        )

        self.assertEqual(
            result["recorded_by"],
            "Synthetic reviewer",
        )

        self.assertEqual(result["setting"], "Maternity")
        self.assertTrue(result["simulation_only"])

    def test_16_utc_timestamp(self):
        result = self.save()

        self.assertEqual(
            result.observed_at,
            self.time.astimezone(UTC),
        )

    def test_17_request_id_is_panel_id(self):
        key = uuid4()
        result = self.save(request=key)
        self.assertEqual(result.panel_id, key)

    def test_18_identical_retry(self):
        key = uuid4()
        first = self.save(request=key)
        second = self.save(request=key)

        self.assertTrue(first.created)
        self.assertFalse(second.created)

        self.assertEqual(first.panel_id, second.panel_id)
        self.assertEqual(self.counts(), (1, 1))

    def test_19_repeated_retries(self):
        key = uuid4()

        for i in range(5):
            result = self.save(request=key)
            self.assertEqual(result.created, i == 0)

        self.assertEqual(self.counts(), (1, 1))

    def test_20_reordered_readings_retry(self):
        key = uuid4()

        self.save(
            self.panel(
                readings=[
                    self.numeric(),
                    self.movement(),
                ]
            ),
            key,
        )

        result = self.save(
            self.panel(
                readings=[
                    self.movement(),
                    self.numeric(),
                ]
            ),
            key,
        )

        self.assertFalse(result.created)
        self.assertEqual(self.counts(), (1, 2))

    def test_21_changed_measurement_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(readings=[self.numeric(150)]),
        )

    def test_22_changed_fetus_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(fetus_id=self.b),
        )

    def test_23_changed_subject_conflict(self):
        self.conflict(
            self.panel(),
            self.maternal(),
        )

    def test_24_changed_recorder_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(recorded_by="Another reviewer"),
        )

    def test_25_changed_setting_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(setting="Another setting"),
        )

    def test_26_changed_timestamp_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(
                observed_at=self.time + timedelta(minutes=1)
            ),
        )

    def test_27_changed_notes_conflict(self):
        self.conflict(
            self.panel(),
            self.panel(notes="Changed notes"),
        )

    def test_28_changed_measurement_count(self):
        self.conflict(
            self.panel(),
            self.panel(
                readings=[
                    self.numeric(),
                    self.movement(),
                ]
            ),
        )

    def test_29_equivalent_timezone_retry(self):
        key = uuid4()

        self.save(request=key)

        result = self.save(
            self.panel(
                observed_at=self.time.astimezone(UTC)
            ),
            key,
        )

        self.assertFalse(result.created)

    def test_30_invalid_request_id(self):
        with self.assertRaises(MaternityObservationError):
            self.save(request="invalid")

        self.assertEqual(self.counts(), (0, 0))

    def test_31_zero_request_id(self):
        with self.assertRaises(MaternityObservationError):
            self.save(request=UUID(int=0))

        self.assertEqual(self.counts(), (0, 0))

    def test_32_unknown_patient(self):
        with self.assertRaises(MaternityRecordingError):
            self.save(patient=uuid4())

        self.assertEqual(self.counts(), (0, 0))

    def test_33_wrong_patient(self):
        with self.assertRaises(MaternityRecordingError):
            self.save(patient=self.other_pid)

        self.assertEqual(self.counts(), (0, 0))

    def test_34_wrong_episode(self):
        with self.assertRaises(MaternityRecordingError):
            self.save(episode=self.other_eid)

        self.assertEqual(self.counts(), (0, 0))

    def test_35_wrong_fetus(self):
        with self.assertRaises(MaternityRecordingError):
            self.save(
                self.panel(fetus_id=self.other_baby)
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_36_mixed_subject_rejected(self):
        with self.assertRaises(MaternityMeasurementError):
            self.save(
                self.panel(
                    readings=[
                        self.numeric(),
                        {
                            "code": "maternal_pulse",
                            "unit": "/min",
                            "number_value": 82,
                        },
                    ]
                )
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_37_incorrect_unit(self):
        with self.assertRaises(MaternityMeasurementError):
            self.save(
                self.panel(
                    readings=[
                        self.numeric() | {"unit": "kg"},
                    ]
                )
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_38_duplicate_measurement(self):
        with self.assertRaises(ValidationError):
            self.panel(
                readings=[
                    self.numeric(),
                    self.numeric(),
                ]
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_39_inactive_patient(self):
        with self.engine.begin() as db:
            db.execute(
                self.patients.update()
                .where(self.patients.c.id == self.pid)
                .values(is_active=False)
            )

        with self.assertRaises(MaternityRecordingError):
            self.save()

        self.assertEqual(self.counts(), (0, 0))

    def test_40_closed_pregnancy(self):
        with self.engine.begin() as db:
            db.execute(
                self.episodes.update()
                .where(self.episodes.c.id == self.eid)
                .values(status="closed")
            )

        with self.assertRaises(MaternityRecordingError):
            self.save()

        self.assertEqual(self.counts(), (0, 0))

    def test_41_delivered_fetus(self):
        with self.engine.begin() as db:
            db.execute(
                self.fetuses.update()
                .where(self.fetuses.c.id == self.a)
                .values(status="delivered")
            )

        with self.assertRaises(MaternityRecordingError):
            self.save()

        self.assertEqual(self.counts(), (0, 0))

    def test_42_before_fetal_identification(self):
        with self.assertRaises(MaternityRecordingError):
            self.save(
                self.panel(
                    observed_at=datetime(
                        2024, 8, 1,
                        tzinfo=UTC,
                    )
                )
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_43_database_rollback(self):
        with self.engine.begin() as db:

            db.execute(
                self.catalogue.delete().where(
                    self.catalogue.c.code == "fetal_movement"
                )
            )

        with self.assertRaises(
            MaternityObservationError
        ) as caught:

            self.save(
                self.panel(
                    readings=[
                        self.numeric(),
                        self.movement(),
                    ]
                )
            )

        self.assertEqual(
            caught.exception.reason,
            "DATABASE_CONFLICT",
        )

        self.assertEqual(self.counts(), (0, 0))

    def test_44_no_partial_record_after_failure(self):

        with self.engine.begin() as db:

            db.execute(
                self.catalogue.delete().where(
                    self.catalogue.c.code == "fetal_movement"
                )
            )

        with self.assertRaises(MaternityObservationError):
            self.save(
                self.panel(
                    readings=[
                        self.numeric(),
                        self.movement(),
                    ]
                )
            )

        result = self.save()

        self.assertTrue(result.created)
        self.assertEqual(self.counts(), (1, 1))

    def test_45_active_session_rejected(self):

        with Session(self.engine) as db:

            with db.begin():

                with self.assertRaises(
                    MaternityObservationError
                ) as caught:

                    record_maternity_observation(
                        db,
                        patient_id=self.pid,
                        pregnancy_id=self.eid,
                        request_id=uuid4(),
                        panel=self.panel(),
                    )

                self.assertEqual(
                    caught.exception.reason,
                    "SESSION_ALREADY_ACTIVE",
                )

    def test_46_explicit_time_required(self):

        panel = MaternityPanelInput.model_validate({
            "simulation_only": True,
            "subject_type": "fetal",
            "fetus_id": self.a,
            "recorded_by": "Synthetic reviewer",
            "setting": "Maternity",
            "readings": [self.numeric()],
        })

        with self.assertRaises(
            MaternityObservationError
        ) as caught:

            self.save(panel)

        self.assertEqual(
            caught.exception.reason,
            "OBSERVATION_TIME_REQUIRED",
        )

    def test_47_changed_identity_conflict(self):

        key = uuid4()

        self.save(request=key)

        with self.assertRaises(
            MaternityObservationError
        ) as caught:

            self.save(
                self.panel(fetus_id=self.other_baby),
                request=key,
                patient=self.other_pid,
                episode=self.other_eid,
            )

        self.assertEqual(
            caught.exception.reason,
            "REQUEST_ID_CONFLICT",
        )

        self.assertEqual(self.counts(), (1, 1))

    def test_48_conflict_preserves_original_value(self):

        key = uuid4()

        self.save(request=key)

        with self.assertRaises(MaternityObservationError):
            self.save(
                self.panel(readings=[self.numeric(180)]),
                request=key,
            )

        self.assertEqual(
            self.saved_readings()[0]["number_value"],
            140,
        )

    def test_49_distinct_request_ids(self):

        first = self.save()
        second = self.save()

        self.assertNotEqual(
            first.panel_id,
            second.panel_id,
        )

        self.assertEqual(self.counts(), (2, 2))

    def test_50_no_duplicate_after_metadata_retry(self):

        key = uuid4()

        panel = self.panel(
            readings=[
                self.numeric() | {
                    "device": "Demo monitor",
                    "method": "Synthetic method",
                    "notes": "Synthetic observation",
                }
            ]
        )

        self.save(panel, key)

        result = self.save(panel, key)

        self.assertFalse(result.created)
        self.assertEqual(self.counts(), (1, 1))

    def test_51_measurement_method_conflict(self):

        self.conflict(
            self.panel(),
            self.panel(
                readings=[
                    self.numeric() | {
                        "method": "Changed method",
                    }
                ]
            ),
        )

    def test_52_context_measurement_blocked(self):

        with self.assertRaises(MaternityMeasurementError):
            self.save(
                self.panel(
                    readings=[{
                        "code": "placental_location",
                        "unit": "-",
                        "text_value": "Synthetic",
                    }]
                )
            )

        self.assertEqual(self.counts(), (0, 0))

    def test_53_ineligible_retry_rejected(self):

        key = uuid4()

        self.save(request=key)

        with self.engine.begin() as db:

            db.execute(
                self.patients.update()
                .where(self.patients.c.id == self.pid)
                .values(is_active=False)
            )

        with self.assertRaises(MaternityRecordingError):
            self.save(request=key)

        self.assertEqual(self.counts(), (1, 1))

    def test_54_receipt_simulation_only(self):

        result = self.save()

        self.assertTrue(result.simulation_only)
        self.assertEqual(result.patient_id, self.pid)
        self.assertEqual(result.pregnancy_id, self.eid)
        self.assertEqual(result.fetus_id, self.a)

    def test_55_independent_maternal_and_fetal_records(self):

        self.save(self.maternal())
        self.save()
        self.save(self.panel(fetus_id=self.b))

        self.assertEqual(self.counts(), (3, 3))
