
import unittest
from uuid import uuid4

if __package__:
    from . import test_delivery_corrections_api as fixtures
else:
    import test_delivery_corrections_api as fixtures


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.t = fixtures.CorrectionApiTests()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()
        self.url = self.t.base + "/review"

    def test_restricted(self):
        self.assertEqual(self.t.client.get(self.url).status_code, 401)

    def test_scoped(self):
        for value in [self.t.p, self.t.e]:
            r = self.t.client.get(self.url.replace(str(value), str(uuid4())), headers=self.t.auth)
            self.assertEqual(r.json()["deliveries"], [])

    def test_history(self):
        self.assertEqual(self.t.correct().status_code, 200)
        r = self.t.client.get(self.url, headers=self.t.auth)
        self.assertEqual(r.headers["cache-control"], "no-store")
        d = r.json()["deliveries"][0]
        self.assertEqual(d["status"], "entered_in_error")
        self.assertEqual(d["records"][0]["record_id"], str(self.t.did))

    def test_target(self):
        self.t.first()
        r = self.t.client.get(self.url, headers=self.t.auth)
        self.assertEqual(r.json()["deliveries"][0]["targets"][0]["fetus_id"], str(self.t.b))
        self.assertNotIn("idempotency_key", r.text)
