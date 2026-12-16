import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import app, market


class Market(unittest.TestCase):
    def test_isolation(self):
        with (
            patch.object(app, "PREVIEW", False),
            patch.dict(app.os.environ, PUBLIC_MARKET="1"),
            patch.object(market, "cache", None),
            patch.object(
                market.research,
                "discover",
                return_value=[
                    dict(
                        source="https://example.com/job",
                        role="AI Engineer",
                        city="Pune",
                        published="",
                        years=None,
                        skills=["Python"],
                        evidence="private content",
                    )
                ],
            ) as requests,
        ):
            client = TestClient(app.app)
            first = client.get("/market")
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json(), client.get("/market").json())
            self.assertEqual(requests.call_count, len(market.BOARDS))
            self.assertTrue(first.json()["jobs"][0]["india"])
            self.assertNotIn("private content", first.text)
            self.assertNotIn("set-cookie", first.headers)

    def test_disabled(self):
        with (
            patch.object(app, "PREVIEW", False),
            patch.dict(app.os.environ, PUBLIC_MARKET="0"),
        ):
            self.assertEqual(TestClient(app.app).get("/market").status_code, 404)
