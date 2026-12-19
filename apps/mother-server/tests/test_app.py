import unittest

from fastapi.testclient import TestClient

from glafira_mother_server.main import create_app


class MotherServerHealthTests(unittest.TestCase):
    def test_liveness_is_available_without_database(self) -> None:
        app = create_app(connect_database=False)
        with TestClient(app) as client:
            response = client.get("/health/live")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "alive")

    def test_readiness_fails_closed_without_database(self) -> None:
        app = create_app(connect_database=False)
        with TestClient(app) as client:
            response = client.get("/health/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "database_not_ready")


if __name__ == "__main__":
    unittest.main()
