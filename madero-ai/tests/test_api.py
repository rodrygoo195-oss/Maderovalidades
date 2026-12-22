import base64
import io
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app import main


def valid_image_base64():
    image = Image.new("RGB", (640, 480), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return base64.b64encode(buffer.getvalue()).decode()


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.payload = {
            "image_base64": valid_image_base64(),
            "mime_type": "image/jpeg",
            "store_code": "0016",
        }

    def test_health_does_not_require_api_key(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["service"], "madero-ai")

    def test_read_requires_configured_server_secret(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.client.post("/v1/read-label", json=self.payload)
        self.assertEqual(response.status_code, 503)

    def test_read_rejects_wrong_server_secret(self):
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            response = self.client.post(
                "/v1/read-label",
                json=self.payload,
                headers={"X-Madero-AI-Key": "wrong-secret"},
            )
        self.assertEqual(response.status_code, 401)

    def test_read_rejects_invalid_image_before_model_load(self):
        payload = {**self.payload, "image_base64": "a" * 64}
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            response = self.client.post(
                "/v1/read-label",
                json=payload,
                headers={"X-Madero-AI-Key": "expected-secret"},
            )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
