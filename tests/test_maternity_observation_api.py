"""PostgreSQL-backed maternity recording API integration tests."""

import unittest

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from uuid import UUID, uuid4

import sqlalchemy as sa

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.database import engine, get_db

from app.models import (
    Patient,
    PregnancyEpisode,
    PregnancyFetus,
    MaternityPanel,
    MaternityReading,
)


UTC = timezone.utc
EAT = timezone(timedelta(hours=3))


class MaternityObservationApiFixture(unittest.TestCase):

    def setUp(self):

        self.connection = self.enterContext(
            engine.connect()
        )

        self.transaction = self.connection.begin()

        self.addCleanup(
            lambda: self.transaction.rollback()
            if self.transaction.is_active else None
        )

        self.connection.execute(sa.text(
            "SET LOCAL lock_timeout = '5s'"
        ))

        self.connection.execute(sa.text(
            "SET LOCAL statement_timeout = '30s'"
        ))

        self.pid = uuid4()
        self.other_pid = uuid4()

        self.eid = uuid4()
        self.other_eid = uuid4()

        self.a = uuid4()
        self.b = uuid4()
        self.other_baby = uuid4()

        self.request_id = uuid4()

        self.time = datetime(
            2024, 10, 10, 12, 0,
            tzinfo=EAT,
        )

        self.create_fixtures()

        def session_override():

            with Session(
                bind=self.connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as session:

                yield session

        self.enterContext(
            patch.dict(
                app.dependency_overrides,
                {get_db: session_override},
            )
        )

        self.client = self.enterContext(
            TestClient(app)
        )

        self.url = (
            f"/patients/{self.pid}/pregnancies/"
            f"{self.eid}/observations"
        )

    def create_fixtures(self):

        self.connection.execute(
            Patient.__table__.insert(),
            [
                {
                    "id": patient_id,
                    "medical_record_number": (
                        "MRN-" + uuid4().hex[:16].upper()
                    ),
                    "first_name": "Synthetic",
                    "last_name": "Maternity",
                    "date_of_birth": date(1994, 5, 10),
                    "sex": "Female",
                    "blood_group": "O+",
                    "is_active": True,
                }
                for patient_id in [
                    self.pid,
                    self.other_pid,
                ]
            ],
        )

        self.connection.execute(
            PregnancyEpisode.__table__.insert(),
            [
                {
                    "id": episode_id,
                    "patient_id": patient_id,
                    "status": "active",
                    "last_menstrual_period": date(2024, 6, 1),
                    "estimated_due_date": date(2025, 3, 8),
                    "fetal_count": count,
                    "recorded_by": "Synthetic API test",
                    "simulation_only": True,
                }
                for episode_id, patient_id, count in [
                    (self.eid, self.pid, 2),
                    (self.other_eid, self.other_pid, 1),
                ]
            ],
        )

        self.connection.execute(
            PregnancyFetus.__table__.insert(),
            [
                {
                    "id": fetus_id,
                    "pregnancy_id": episode_id,
                    "fetus_number": number,
                    "identifier_label": label,
                    "identified_on": date(2024, 9, 7),
                    "status": "active",
                    "recorded_by": "Synthetic API test",
                    "simulation_only": True,
                }
                for fetus_id, episode_id, number, label in [
                    (self.a, self.eid, 1, "Baby A"),
                    (self.b, self.eid, 2, "Baby B"),
                    (self.other_baby, self.other_eid, 1, "Baby A"),
                ]
            ],
        )

    def numeric(self, code, unit, value):

        return {
            "code": code,
            "unit": unit,
            "revision": 1,
            "number_value": value,
        }

    def fetal(self, **changes):

        payload = {
            "simulation_only": True,
            "subject_type": "fetal",
            "fetus_id": str(self.a),
            "recorded_by": "Synthetic API reviewer",
            "setting": "Maternity",
            "observed_at": self.time.isoformat(),
            "readings": [
                self.numeric(
                    "fetal_heart_rate",
                    "/min",
                    140,
                )
            ],
        }

        payload.update(changes)

        return payload

    def maternal(self, **changes):

        payload = self.fetal(
            subject_type="maternal",
            fetus_id=None,
            readings=[
                self.numeric(
                    "maternal_pulse",
                    "/min",
                    82,
                )
            ],
        )

        payload.update(changes)

        return payload

    def post(
        self,
        payload=None,
        key=None,
        url=None,
    ):

        return self.client.post(
            url or self.url,
            headers={
                "Idempotency-Key": str(
                    self.request_id if key is None else key
                )
            },
            json=self.fetal() if payload is None else payload,
        )

    def counts(self):

        panels = MaternityPanel.__table__
        readings = MaternityReading.__table__

        panel_count = self.connection.scalar(
            sa.select(sa.func.count())
            .select_from(panels)
            .where(
                panels.c.patient_id.in_([
                    self.pid,
                    self.other_pid,
                ])
            )
        )

        reading_count = self.connection.scalar(
            sa.select(sa.func.count())
            .select_from(
                readings.join(
                    panels,
                    readings.c.panel_id == panels.c.id,
                )
            )
            .where(
                panels.c.patient_id.in_([
                    self.pid,
                    self.other_pid,
                ])
            )
        )

        return panel_count, reading_count

    def assert_status(self, response, expected):

        self.assertEqual(
            response.status_code,
            expected,
            response.text,
        )

    def reject(
        self,
        response,
        expected,
        reason=None,
    ):

        self.assert_status(response, expected)

        if reason is not None:

            detail = response.json()["detail"]

            self.assertEqual(
                detail["reason"],
                reason,
            )

        self.assertEqual(self.counts(), (0, 0))



class MaternityObservationApiTests(MaternityObservationApiFixture):

    def test_01_maternal_recording(self):
        response = self.post(self.maternal())
        self.assert_status(response, 201)
        data = response.json()
        self.assertEqual(data["subject_type"], "maternal")
        self.assertIsNone(data["fetus_id"])
        self.assertEqual(self.counts(), (1, 1))

    def test_02_fetal_recording(self):
        response = self.post()
        self.assert_status(response, 201)
        self.assertEqual(
            response.json()["fetus_id"],
            str(self.a),
        )

    def test_03_second_twin(self):
        response = self.post(
            self.fetal(fetus_id=str(self.b))
        )
        self.assert_status(response, 201)
        self.assertEqual(
            response.json()["fetus_id"],
            str(self.b),
        )

    def test_04_independent_twins(self):
        self.assert_status(self.post(), 201)

        second = self.post(
            self.fetal(
                fetus_id=str(self.b),
                readings=[
                    self.numeric(
                        "fetal_heart_rate",
                        "/min",
                        152,
                    )
                ],
            ),
            key=uuid4(),
        )

        self.assert_status(second, 201)
        self.assertEqual(self.counts(), (2, 2))

        panels = MaternityPanel.__table__
        readings = MaternityReading.__table__

        rows = self.connection.execute(
            sa.select(
                panels.c.fetus_id,
                readings.c.number_value,
            )
            .select_from(
                panels.join(
                    readings,
                    panels.c.id == readings.c.panel_id,
                )
            )
            .where(panels.c.pregnancy_id == self.eid)
        ).all()

        values = dict(rows)

        self.assertEqual(values[self.a], 140)
        self.assertEqual(values[self.b], 152)

    def test_05_multiple_readings(self):
        response = self.post(
            self.fetal(
                readings=[
                    self.numeric(
                        "fetal_heart_rate",
                        "/min",
                        140,
                    ),
                    self.numeric(
                        "estimated_fetal_weight",
                        "g",
                        1450,
                    ),
                ]
            )
        )

        self.assert_status(response, 201)
        self.assertEqual(response.json()["reading_count"], 2)
        self.assertEqual(self.counts(), (1, 2))

    def test_06_text_measurement(self):
        response = self.post(
            self.fetal(
                readings=[{
                    "code": "fetal_position",
                    "unit": "-",
                    "text_value": "Synthetic position",
                }]
            )
        )

        self.assert_status(response, 201)

    def test_07_missing_measurement(self):
        response = self.post(
            self.fetal(
                readings=[{
                    "code": "fetal_movement",
                    "unit": "-",
                    "missing_reason": "Not assessed",
                }]
            )
        )

        self.assert_status(response, 201)

    def test_08_request_uuid_preserved(self):
        response = self.post()
        self.assert_status(response, 201)
        self.assertEqual(
            UUID(response.json()["panel_id"]),
            self.request_id,
        )

    def test_09_duplicate_replay(self):
        first = self.post()
        second = self.post()

        self.assert_status(first, 201)
        self.assert_status(second, 200)

        self.assertTrue(first.json()["created"])
        self.assertFalse(second.json()["created"])

        self.assertEqual(
            first.json()["panel_id"],
            second.json()["panel_id"],
        )

        self.assertEqual(self.counts(), (1, 1))

    def test_10_five_retries(self):
        for index in range(5):
            response = self.post()
            self.assert_status(
                response,
                201 if index == 0 else 200,
            )

        self.assertEqual(self.counts(), (1, 1))

    def test_11_changed_value_conflict(self):
        self.assert_status(self.post(), 201)

        response = self.post(
            self.fetal(
                readings=[
                    self.numeric(
                        "fetal_heart_rate",
                        "/min",
                        151,
                    )
                ]
            )
        )

        self.assert_status(response, 409)

        self.assertEqual(
            response.json()["detail"]["reason"],
            "REQUEST_ID_CONFLICT",
        )

        self.assertEqual(self.counts(), (1, 1))

    def test_12_conflicting_twin_identity(self):
        self.assert_status(self.post(), 201)

        response = self.post(
            self.fetal(fetus_id=str(self.b))
        )

        self.assert_status(response, 409)
        self.assertEqual(self.counts(), (1, 1))

    def test_13_conflicting_maternal_identity(self):
        self.assert_status(self.post(), 201)
        self.assert_status(self.post(self.maternal()), 409)
        self.assertEqual(self.counts(), (1, 1))

    def test_14_changed_timestamp(self):
        self.assert_status(self.post(), 201)

        response = self.post(
            self.fetal(
                observed_at=(
                    self.time + timedelta(minutes=1)
                ).isoformat()
            )
        )

        self.assert_status(response, 409)
        self.assertEqual(self.counts(), (1, 1))

    def test_15_equivalent_timezone_retry(self):
        self.assert_status(self.post(), 201)

        response = self.post(
            self.fetal(
                observed_at=self.time.astimezone(
                    UTC
                ).isoformat()
            )
        )

        self.assert_status(response, 200)
        self.assertEqual(self.counts(), (1, 1))

    def test_16_missing_idempotency_header(self):
        response = self.client.post(
            self.url,
            json=self.fetal(),
        )

        self.reject(response, 422)

    def test_17_invalid_idempotency_header(self):
        self.reject(
            self.post(key="invalid"),
            422,
        )

    def test_18_zero_request_uuid(self):
        self.reject(
            self.post(key=UUID(int=0)),
            422,
            "INVALID_REQUEST_ID",
        )

    def test_19_missing_explicit_time(self):
        payload = self.fetal()
        del payload["observed_at"]
        self.reject(self.post(payload), 422)

    def test_20_future_time(self):
        response = self.post(
            self.fetal(
                observed_at=(
                    datetime.now(UTC) + timedelta(days=1)
                ).isoformat()
            )
        )

        self.reject(response, 422)

    def test_21_timezone_required(self):
        self.reject(
            self.post(
                self.fetal(
                    observed_at="2024-10-10T12:00:00"
                )
            ),
            422,
        )

    def test_22_unknown_patient(self):
        url = (
            f"/patients/{uuid4()}/pregnancies/"
            f"{self.eid}/observations"
        )

        self.reject(
            self.post(url=url),
            404,
            "PATIENT_NOT_FOUND",
        )

    def test_23_wrong_patient(self):
        url = (
            f"/patients/{self.other_pid}/pregnancies/"
            f"{self.eid}/observations"
        )

        self.reject(
            self.post(url=url),
            404,
            "PREGNANCY_NOT_FOUND",
        )

    def test_24_unknown_pregnancy(self):
        url = (
            f"/patients/{self.pid}/pregnancies/"
            f"{uuid4()}/observations"
        )

        self.reject(
            self.post(url=url),
            404,
            "PREGNANCY_NOT_FOUND",
        )

    def test_25_unknown_fetus(self):
        self.reject(
            self.post(
                self.fetal(fetus_id=str(uuid4()))
            ),
            404,
            "FETUS_NOT_FOUND",
        )

    def test_26_cross_pregnancy_fetus(self):
        self.reject(
            self.post(
                self.fetal(
                    fetus_id=str(self.other_baby)
                )
            ),
            404,
            "FETUS_NOT_FOUND",
        )

    def test_27_inactive_patient(self):

        table = Patient.__table__

        self.connection.execute(
            table.update()
            .where(table.c.id == self.pid)
            .values(is_active=False)
        )

        self.reject(
            self.post(),
            409,
            "PATIENT_INACTIVE",
        )

    def test_28_closed_pregnancy(self):

        table = PregnancyEpisode.__table__

        self.connection.execute(
            table.update()
            .where(table.c.id == self.eid)
            .values(status="closed")
        )

        self.reject(
            self.post(),
            409,
            "PREGNANCY_NOT_ACTIVE",
        )

    def test_29_delivered_fetus(self):

        table = PregnancyFetus.__table__

        self.connection.execute(
            table.update()
            .where(table.c.id == self.a)
            .values(status="delivered")
        )

        self.reject(
            self.post(),
            409,
            "FETUS_NOT_ACTIVE",
        )

    def test_30_before_fetal_identification(self):
        self.reject(
            self.post(
                self.fetal(
                    observed_at="2024-09-06T12:00:00+03:00"
                )
            ),
            422,
            "OBSERVATION_BEFORE_IDENTIFICATION",
        )

    def test_31_before_pregnancy(self):
        self.reject(
            self.post(
                self.maternal(
                    observed_at="2024-05-30T12:00:00+03:00"
                )
            ),
            422,
            "OBSERVATION_BEFORE_PREGNANCY",
        )

    def test_32_maternal_code_on_fetus(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "maternal_pulse",
                            "/min",
                            82,
                        )
                    ]
                )
            ),
            422,
            "SUBJECT_MISMATCH",
        )

    def test_33_fetal_code_on_mother(self):
        self.reject(
            self.post(
                self.maternal(
                    readings=[
                        self.numeric(
                            "fetal_heart_rate",
                            "/min",
                            140,
                        )
                    ]
                )
            ),
            422,
            "SUBJECT_MISMATCH",
        )

    def test_34_pregnancy_context_blocked(self):
        self.reject(
            self.post(
                self.maternal(
                    readings=[{
                        "code": "placental_location",
                        "unit": "-",
                        "text_value": "Synthetic",
                    }]
                )
            ),
            422,
            "CONTEXT_REQUIRED",
        )

    def test_35_wrong_unit(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "estimated_fetal_weight",
                            "kg",
                            1,
                        )
                    ]
                )
            ),
            422,
            "UNIT_MISMATCH",
        )

    def test_36_negative_value(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "fetal_heart_rate",
                            "/min",
                            -1,
                        )
                    ]
                )
            ),
            422,
            "NEGATIVE_VALUE",
        )

    def test_37_invalid_percentage(self):
        self.reject(
            self.post(
                self.maternal(
                    readings=[
                        self.numeric(
                            "cervical_effacement",
                            "%",
                            101,
                        )
                    ]
                )
            ),
            422,
            "INVALID_PERCENTAGE",
        )

    def test_38_fractional_count(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "fetal_movement_count",
                            "1",
                            1.5,
                        )
                    ]
                )
            ),
            422,
            "WHOLE_NUMBER_REQUIRED",
        )

    def test_39_zero_preserved(self):

        response = self.post(
            self.fetal(
                readings=[
                    self.numeric(
                        "fetal_movement_count",
                        "1",
                        0,
                    )
                ]
            )
        )

        self.assert_status(response, 201)

        table = MaternityReading.__table__

        value = self.connection.scalar(
            sa.select(table.c.number_value)
            .where(table.c.panel_id == self.request_id)
        )

        self.assertEqual(value, 0)

    def test_40_missing_reason_required(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[{
                        "code": "fetal_heart_rate",
                        "unit": "/min",
                    }]
                )
            ),
            422,
        )

    def test_41_value_and_missing_reason(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[{
                        "code": "fetal_heart_rate",
                        "unit": "/min",
                        "number_value": 140,
                        "missing_reason": "Unavailable",
                    }]
                )
            ),
            422,
        )

    def test_42_duplicate_measurement(self):
        item = self.numeric(
            "fetal_heart_rate",
            "/min",
            140,
        )

        self.reject(
            self.post(
                self.fetal(readings=[item, item])
            ),
            422,
        )

    def test_43_empty_measurements(self):
        self.reject(
            self.post(
                self.fetal(readings=[])
            ),
            422,
        )

    def test_44_fetal_identity_required(self):
        self.reject(
            self.post(
                self.fetal(fetus_id=None)
            ),
            422,
        )

    def test_45_maternal_fetal_identity_rejected(self):
        self.reject(
            self.post(
                self.maternal(fetus_id=str(self.a))
            ),
            422,
        )

    def test_46_non_simulation_rejected(self):
        self.reject(
            self.post(
                self.fetal(simulation_only=False)
            ),
            422,
        )

    def test_47_patient_identity_override(self):
        self.reject(
            self.post(
                self.fetal(patient_id=str(self.other_pid))
            ),
            422,
        )

    def test_48_pregnancy_identity_override(self):
        self.reject(
            self.post(
                self.fetal(
                    pregnancy_id=str(self.other_eid)
                )
            ),
            422,
        )

    def test_49_reading_subject_override(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[{
                        "code": "fetal_heart_rate",
                        "unit": "/min",
                        "number_value": 140,
                        "subject_ref": "Baby B",
                    }]
                )
            ),
            422,
        )

    def test_50_scoring_override_rejected(self):
        self.reject(
            self.post(
                self.fetal(
                    calculate_news2=True
                )
            ),
            422,
        )

    def test_51_ai_override_rejected(self):
        self.reject(
            self.post(
                self.fetal(
                    calculate_ai=True
                )
            ),
            422,
        )

    def test_52_mixed_submission_rollback(self):
        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "fetal_heart_rate",
                            "/min",
                            140,
                        ),
                        self.numeric(
                            "maternal_pulse",
                            "/min",
                            82,
                        ),
                    ]
                )
            ),
            422,
            "SUBJECT_MISMATCH",
        )

    def test_53_response_identity(self):
        response = self.post()

        self.assert_status(response, 201)

        data = response.json()

        self.assertEqual(data["patient_id"], str(self.pid))
        self.assertEqual(data["pregnancy_id"], str(self.eid))
        self.assertEqual(data["fetus_id"], str(self.a))
        self.assertTrue(data["simulation_only"])
        self.assertEqual(data["reading_count"], 1)

    def test_54_no_store_response(self):
        response = self.post()

        self.assert_status(response, 201)

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store",
        )

    def test_55_request_header_echo(self):
        response = self.post()

        self.assert_status(response, 201)

        self.assertEqual(
            response.headers["Idempotency-Key"],
            str(self.request_id),
        )

    def test_56_no_adult_scoring_side_effects(self):

        tables = [
            "clinical_observations",
            "clinical_alerts",
            "news2_assessments",
            "ai_assessments",
            "assessment_contexts",
        ]

        def counts():

            return {
                name: self.connection.execute(
                    sa.text(
                        f'SELECT count(*) FROM "{name}"'
                    )
                ).scalar_one()
                for name in tables
            }

        before = counts()

        self.assert_status(self.post(), 201)

        self.assertEqual(counts(), before)

    def test_57_endpoint_openapi(self):

        data = self.client.get(
            "/openapi.json"
        ).json()

        path = (
            "/patients/{patient_id}/pregnancies/"
            "{episode_id}/observations"
        )

        self.assertIn(path, data["paths"])
        self.assertIn("post", data["paths"][path])

    def test_58_invalid_request_does_not_consume_uuid(self):

        self.reject(
            self.post(
                self.fetal(
                    readings=[
                        self.numeric(
                            "fetal_heart_rate",
                            "/min",
                            -1,
                        )
                    ]
                )
            ),
            422,
            "NEGATIVE_VALUE",
        )

        response = self.post()

        self.assert_status(response, 201)
        self.assertEqual(self.counts(), (1, 1))

    def test_59_metadata_preservation(self):

        response = self.post(
            self.fetal(
                readings=[{
                    "code": "fetal_heart_rate",
                    "unit": "/min",
                    "number_value": 140,
                    "device": "Synthetic monitor",
                    "method": "Synthetic method",
                    "notes": "Demonstration record",
                }]
            )
        )

        self.assert_status(response, 201)

        table = MaternityReading.__table__

        row = self.connection.execute(
            sa.select(table)
            .where(table.c.panel_id == self.request_id)
        ).mappings().one()

        self.assertEqual(row["device"], "Synthetic monitor")
        self.assertEqual(row["method"], "Synthetic method")
        self.assertEqual(row["notes"], "Demonstration record")

    def test_60_transaction_remains_isolated(self):

        self.assert_status(self.post(), 201)

        self.assertTrue(self.transaction.is_active)
        self.assertEqual(self.counts(), (1, 1))
