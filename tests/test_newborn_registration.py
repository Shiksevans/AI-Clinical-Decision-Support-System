"""Rollback-only API tests using the delivery suite's synthetic twins."""
import unittest
from uuid import uuid4, UUID
from unittest.mock import patch
from datetime import date, time

import sqlalchemy as sa
if __package__:
    from . import test_birth_outcomes_api as fixtures
else:
    import test_birth_outcomes_api as fixtures

from app.services.newborns import B, P, L


class NewbornTests(unittest.TestCase):
    def setUp(self):
        t = self.t = fixtures.BirthOutcomeTests()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.time = "2024-10-10T21:15:00Z"
        t.ready()
        r = t.submit(outcome_code="live_birth")
        self.assertEqual(r.status_code, 201)
        self.b = r.json()["id"]
        self.key = str(uuid4())
        self.payload = dict(first_name="Demo", last_name="Twin", linked_by="Tester",
                            sex="Unknown", simulation_only=True, fetus_id=str(t.b))
        if self._testMethodName != "test_incomplete":
            code = "other" if self._testMethodName == "test_other" else "live_birth"
            r = t.submit(str(uuid4()), fetus_id=str(t.f), birth_order=2, outcome_code=code)
            self.assertEqual(r.status_code, 201)
            self.a = r.json()["id"]
            self.assertEqual(t.finish(t.path).status_code, 200)

    def send(self, outcome=None, key=None, **changes):
        return self.t.client.post(self.t.url + "/" + (outcome or self.b) + "/newborn",
                                  headers={"Idempotency-Key": key or self.key},
                                  json=self.payload | changes)

    def test_twins(self):
        one = self.send()
        two = self.send(self.a, str(uuid4()), fetus_id=str(self.t.f))
        self.assertEqual((one.status_code, two.status_code), (201, 201))
        self.assertNotEqual(one.json()["newborn_patient_id"], two.json()["newborn_patient_id"])
        self.assertEqual(one.json()["maternal_patient_id"], str(self.t.p))
        self.assertEqual(two.json()["birth_outcome_id"], self.a)

    def test_eat(self):
        child = UUID(self.send().json()["newborn_patient_id"])
        self.assertEqual(self.t.c.scalar(sa.select(P.c.date_of_birth).where(P.c.id == child)),
                         date(2024, 10, 11))
        row = self.t.c.execute(sa.select(B).where(B.c.patient_id == child)).one()
        self.assertEqual((row.local_birth_time, row.utc_offset_minutes), (time(0, 15), 180))

    def test_replay(self):
        original = self.send()
        replay = self.send()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(original.json(), replay.json())

    def test_changed(self):
        self.send()
        self.assertEqual(self.send(first_name="Changed").status_code, 409)

    def test_duplicate(self):
        self.send()
        self.assertEqual(self.send(key=str(uuid4())).status_code, 409)

    def test_wrong_twin(self):
        self.assertEqual(self.send(fetus_id=str(self.t.f)).status_code, 404)

    def test_other(self):
        self.assertEqual(self.send(self.a, fetus_id=str(self.t.f)).status_code, 409)

    def test_incomplete(self):
        self.assertEqual(self.send().status_code, 409)

    def test_unknown(self):
        self.assertEqual(self.send(str(uuid4())).status_code, 404)

    def test_strict(self):
        for change in [dict(first_name=" "), dict(linked_by=" "), dict(simulation_only=False),
                       dict(simulation_only=1), dict(newborn_patient_id=str(uuid4()))]:
            self.assertEqual(self.send(**change).status_code, 422)

    def test_rollback(self):
        query = sa.select(sa.func.count()).select_from(P)
        before = self.t.c.scalar(query)
        with patch.object(L, "insert", side_effect=sa.exc.IntegrityError("", {}, Exception())):
            self.assertEqual(self.send().status_code, 409)
        self.assertEqual(self.t.c.scalar(query), before)
        self.assertEqual(self.send().status_code, 201)

    def test_profile_empty(self):
        result = self.t.client.get(self.t.url + "/" + self.b + "/newborn")
        self.assertEqual(result.status_code, 200)
        self.assertIsNone(result.json()["profile"])
        self.assertFalse(result.json()["history"])

    def test_profile_twins(self):
        child = self.send().json()["newborn_patient_id"]
        first = self.t.client.get(self.t.url + "/" + self.b + "/newborn")
        self.assertEqual(first.headers["cache-control"], "no-store")
        self.assertEqual(first.json()["profile"]["id"], child)
        self.assertEqual(first.json()["fetus_id"], str(self.t.b))
        self.assertIsNone(self.t.client.get(self.t.url + "/" + self.a + "/newborn").json()["profile"])

    def test_profile_wrong_owner(self):
        self.send()
        for identity in [self.t.p, self.t.e]:
            path = self.t.url.replace(str(identity), str(uuid4())) + "/" + self.b + "/newborn"
            self.assertEqual(self.t.client.get(path).status_code, 404)
