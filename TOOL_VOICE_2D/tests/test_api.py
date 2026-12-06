import unittest

from fastapi.testclient import TestClient

from app import app


class TestFastAPIApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_and_tags_and_engines(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

        r_tags = self.client.get("/api/tags")
        self.assertEqual(r_tags.status_code, 200)
        self.assertIn("curious", r_tags.json()["emotions"])

        r_eng = self.client.get("/api/engines")
        self.assertEqual(r_eng.status_code, 200)
        ids = [e["engine_id"] for e in r_eng.json()]
        self.assertIn("vieneu_v3turbo", ids)

    def test_root_web_ui_loads(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("TOOL_VOICE_2D", r.text)

    def test_preview_parse_endpoint(self):
        r = self.client.post(
            "/api/script/preview-parse",
            json={"script_with_emotions": "[curious] Xin chào!\n[bad_tag] Thế giới.", "line_mode": True},
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["total_sentences"], 2)
        self.assertIn("[bad_tag]", data["invalid_tags"])


if __name__ == "__main__":
    unittest.main()

