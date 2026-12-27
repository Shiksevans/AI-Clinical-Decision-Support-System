import unittest

from fastapi.testclient import TestClient

from app.main import app


class SystemTests(unittest.TestCase):
    def test_health(self):
        with TestClient(app) as client:
            response = client.get("/health")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})

    def test_simulation_mode_and_docs(self):
        with TestClient(app) as client:
            root = client.get("/").json()
            self.assertEqual(root["mode"], "simulation")
            self.assertEqual(client.get(root["docs"]).status_code, 200)
