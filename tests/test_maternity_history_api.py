"""Transactional maternity history and trend API tests."""

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from tests.test_maternity_observation_api import (
    MaternityObservationApiFixture,
)


class MaternityHistoryTests(MaternityObservationApiFixture):

    def save(self, payload):
        response = self.post(payload, key=uuid4())
        self.assert_status(response, 201)
        return response.json()["panel_id"]

    def get_history(self, **params):
        return self.client.get(self.url, params=params)

    def maternal_history(self, **params):
        return self.get_history(
            subject_type="maternal",
            **params,
        )

    def fetal_history(self, baby=None, **params):
        return self.get_history(
            subject_type="fetal",
            fetus_id=str(baby or self.a),
            **params,
        )

    def trend(self, code="fetal_heart_rate", **params):
        query = {
            "subject_type": "fetal",
            "fetus_id": str(self.a),
        }
        query.update(params)

        return self.client.get(
            self.url + "/trends/" + code,
            params=query,
        )

    def detail(self, panel_id, baby=None):
        return self.client.get(
            self.url + "/" + str(panel_id),
            params={
                "subject_type": "fetal",
                "fetus_id": str(baby or self.a),
            },
        )

    def record_series(self):
        for index, value in enumerate([130, 140, 150]):
            self.save(self.fetal(
                observed_at=(
                    self.time + timedelta(hours=index)
                ).isoformat(),
                readings=[
                    self.numeric("fetal_heart_rate", "/min", value)
                ],
            ))

    def test_01_empty_maternal_history(self):
        response = self.maternal_history()
        self.assert_status(response, 200)
        self.assertEqual(response.json()["items"], [])
        self.assertEqual(response.json()["total"], 0)

    def test_02_empty_fetal_history(self):
        response = self.fetal_history()
        self.assert_status(response, 200)
        self.assertEqual(response.json()["total"], 0)

    def test_03_maternal_history(self):
        panel = self.save(self.maternal())
        data = self.maternal_history().json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["panel_id"], panel)
        self.assertIsNone(data["items"][0]["fetus_id"])

    def test_04_fetal_history(self):
        panel = self.save(self.fetal())
        data = self.fetal_history().json()
        self.assertEqual(data["items"][0]["panel_id"], panel)
        self.assertEqual(data["items"][0]["fetus_id"], str(self.a))

    def test_05_independent_twins(self):
        first = self.save(self.fetal())
        second = self.save(self.fetal(fetus_id=str(self.b)))
        a = self.fetal_history(self.a).json()
        b = self.fetal_history(self.b).json()
        self.assertEqual(a["total"], 1)
        self.assertEqual(b["total"], 1)
        self.assertEqual(a["items"][0]["panel_id"], first)
        self.assertEqual(b["items"][0]["panel_id"], second)

    def test_06_subject_isolation(self):
        self.save(self.fetal())
        self.assertEqual(self.maternal_history().json()["total"], 0)

    def test_07_missing_subject(self):
        self.assert_status(self.get_history(), 422)

    def test_08_invalid_subject(self):
        self.assert_status(
            self.get_history(subject_type="unknown"), 422
        )

    def test_09_missing_fetal_identity(self):
        self.assert_status(
            self.get_history(subject_type="fetal"), 422
        )

    def test_10_maternal_with_fetus(self):
        self.assert_status(
            self.maternal_history(fetus_id=str(self.a)), 422
        )

    def test_11_unknown_fetus(self):
        self.assert_status(self.fetal_history(uuid4()), 404)

    def test_12_other_pregnancy_fetus(self):
        self.assert_status(self.fetal_history(self.other_baby), 404)

    def test_13_wrong_patient(self):
        url = self.url.replace(str(self.pid), str(self.other_pid))
        response = self.client.get(
            url, params={"subject_type": "maternal"}
        )
        self.assert_status(response, 404)

    def test_14_unknown_episode(self):
        url = self.url.replace(str(self.eid), str(uuid4()))
        self.assert_status(
            self.client.get(url, params={"subject_type": "maternal"}),
            404,
        )

    def test_15_detail(self):
        panel = self.save(self.fetal())
        response = self.detail(panel)
        self.assert_status(response, 200)
        self.assertEqual(response.json()["reading_count"], 1)

    def test_16_wrong_twin_detail(self):
        panel = self.save(self.fetal())
        self.assert_status(self.detail(panel, self.b), 404)

    def test_17_unknown_panel(self):
        self.assert_status(self.detail(uuid4()), 404)

    def test_18_reading_metadata(self):
        panel = self.save(self.fetal())
        reading = self.detail(panel).json()["readings"][0]
        self.assertEqual(reading["code"], "fetal_heart_rate")
        self.assertEqual(reading["unit"], "/min")
        self.assertEqual(reading["revision"], 1)
        self.assertEqual(Decimal(reading["number_value"]), 140)
        self.assertTrue(reading["label"])

    def test_19_notes_preserved(self):
        panel = self.save(self.fetal(notes="Synthetic history"))
        data = self.detail(panel).json()
        self.assertEqual(data["notes"], "Synthetic history")

    def test_20_pagination(self):
        self.record_series()
        first = self.fetal_history(limit=2).json()
        second = self.fetal_history(limit=2, page=2).json()
        self.assertEqual(first["total"], 3)
        self.assertEqual(first["total_pages"], 2)
        self.assertEqual(len(first["items"]), 2)
        self.assertTrue(first["has_next"])
        self.assertEqual(len(second["items"]), 1)
        self.assertFalse(second["has_next"])

    def test_21_invalid_page(self):
        self.assert_status(self.fetal_history(page=0), 422)

    def test_22_excessive_limit(self):
        self.assert_status(self.fetal_history(limit=101), 422)

    def test_23_empty_later_page(self):
        self.save(self.fetal())
        data = self.fetal_history(page=2).json()
        self.assertEqual(data["items"], [])
        self.assertEqual(data["total"], 1)

    def test_24_newest_first(self):
        self.record_series()
        data = self.fetal_history().json()
        values = [
            Decimal(item["readings"][0]["number_value"])
            for item in data["items"]
        ]
        self.assertEqual(values, [150, 140, 130])

    def test_25_date_filter(self):
        self.save(self.fetal())
        data = self.fetal_history(
            start_date="2024-10-10",
            end_date="2024-10-10",
        ).json()
        self.assertEqual(data["total"], 1)

    def test_26_date_exclusion(self):
        self.save(self.fetal())
        data = self.fetal_history(end_date="2024-10-09").json()
        self.assertEqual(data["total"], 0)

    def test_27_reversed_date_filter(self):
        self.assert_status(
            self.fetal_history(
                start_date="2024-10-11",
                end_date="2024-10-10",
            ),
            422,
        )

    def test_28_east_africa_midnight(self):
        self.save(self.fetal(
            observed_at="2024-10-09T21:00:00+00:00"
        ))
        data = self.fetal_history(
            start_date="2024-10-10",
            end_date="2024-10-10",
        ).json()
        self.assertEqual(data["total"], 1)

    def test_29_chronological_trends(self):
        self.record_series()
        response = self.trend()
        self.assert_status(response, 200)
        values = [
            Decimal(point["value"])
            for point in response.json()["points"]
        ]
        self.assertEqual(values, [130, 140, 150])

    def test_30_recent_trend_window(self):
        self.record_series()
        data = self.trend(limit=2).json()
        self.assertTrue(data["truncated"])
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["returned"], 2)
        self.assertEqual(
            [Decimal(p["value"]) for p in data["points"]],
            [140, 150],
        )

    def test_31_twin_trend_isolation(self):
        self.save(self.fetal())
        data = self.trend(fetus_id=str(self.b)).json()
        self.assertEqual(data["points"], [])

    def test_32_maternal_trends(self):
        self.save(self.maternal())
        response = self.client.get(
            self.url + "/trends/maternal_pulse",
            params={"subject_type": "maternal"},
        )
        self.assert_status(response, 200)
        self.assertEqual(
            Decimal(response.json()["points"][0]["value"]), 82
        )

    def test_33_wrong_measurement_subject(self):
        self.assert_status(self.trend("maternal_pulse"), 422)

    def test_34_unknown_measurement(self):
        self.assert_status(self.trend("unknown_measurement"), 422)

    def test_35_text_trend_rejected(self):
        self.assert_status(self.trend("fetal_lie"), 422)

    def test_36_unknown_revision(self):
        self.assert_status(self.trend(revision=999999), 404)

    def test_37_trend_limit(self):
        self.assert_status(self.trend(limit=501), 422)

    def test_38_missing_measurement_preserved(self):
        self.save(self.fetal(readings=[{
            "code": "fetal_heart_rate",
            "unit": "/min",
            "revision": 1,
            "missing_reason": "Not assessed",
        }]))
        data = self.trend().json()
        point = data["points"][0]
        self.assertIsNone(point["value"])
        self.assertEqual(point["missing_reason"], "Not assessed")

    def test_39_no_store_headers(self):
        panel = self.save(self.fetal())
        for response in [
            self.fetal_history(),
            self.detail(panel),
            self.trend(),
        ]:
            self.assert_status(response, 200)
            self.assertEqual(
                response.headers.get("cache-control"), "no-store"
            )

    def test_40_retrieval_does_not_create_records(self):
        panel = self.save(self.fetal())
        before = self.counts()
        self.fetal_history()
        self.detail(panel)
        self.trend()
        self.assertEqual(self.counts(), before)

    def test_41_multiple_readings_one_panel(self):
        self.save(self.fetal(readings=[
            self.numeric("fetal_heart_rate", "/min", 140),
            self.numeric("fhr_baseline", "/min", 135),
        ]))
        data = self.fetal_history(limit=1).json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["reading_count"], 2)
        self.assertEqual(len(data["items"][0]["readings"]), 2)

    def test_42_text_reading_history(self):
        panel = self.save(self.fetal(readings=[{
            "code": "fetal_lie",
            "revision": 1,
            "unit": "-",
            "text_value": "Synthetic longitudinal entry",
        }]))
        reading = self.detail(panel).json()["readings"][0]
        self.assertEqual(
            reading["text_value"], "Synthetic longitudinal entry"
        )

    def test_43_maternal_detail(self):
        panel = self.save(self.maternal())
        response = self.client.get(
            self.url + "/" + panel,
            params={"subject_type": "maternal"},
        )
        self.assert_status(response, 200)
        self.assertIsNone(response.json()["fetus_id"])

    def test_44_trend_date_exclusion(self):
        self.save(self.fetal())
        data = self.trend(start_date="2024-10-11").json()
        self.assertEqual(data["returned"], 0)

    def test_45_stable_pagination(self):
        for _ in range(4):
            self.save(self.fetal())

        first = self.fetal_history(page=1, limit=2).json()
        second = self.fetal_history(page=2, limit=2).json()

        ids = [
            row["panel_id"]
            for row in first["items"] + second["items"]
        ]

        self.assertEqual(len(set(ids)), 4)
