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


class FakeEngine:
    def read(self, image):
        return [
            {"text": "HAMBURGUER ARTESANAL", "confidence": 0.99},
            {"text": "LOTE ABC123", "confidence": 0.98},
            {"text": "VALIDADE 25/12/2027", "confidence": 0.99},
        ]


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

    def test_startup_preloads_model_when_enabled_and_configured(self):
        with patch.dict(os.environ, {"MADERO_AI_PRELOAD_OCR": "true", "MADERO_AI_API_KEY": "expected-secret"}):
            with patch.object(main, "get_engine") as engine:
                main.preload_ocr_engine()
        engine.assert_called_once()

    def test_startup_skips_model_preload_when_disabled(self):
        with patch.dict(os.environ, {"MADERO_AI_PRELOAD_OCR": "false", "MADERO_AI_API_KEY": "expected-secret"}):
            with patch.object(main, "get_engine") as engine:
                main.preload_ocr_engine()
        engine.assert_not_called()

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

    def test_read_returns_structured_result_with_mocked_ocr_engine(self):
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            with patch.object(main, "get_engine", return_value=FakeEngine()):
                response = self.client.post(
                    "/v1/read-label",
                    json=self.payload,
                    headers={"X-Madero-AI-Key": "expected-secret"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["expiry_date"], "2027-12-25")
        self.assertTrue(response.json()["requires_human_confirmation"])

    def test_read_checks_existing_store_catalog_for_possible_duplicate(self):
        payload = {
            **self.payload,
            "existing_products": [
                {"product": "HAMBURGUER ARTESANAL", "lot": "ABC123", "expiry_date": "2027-12-25"}
            ],
        }
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            with patch.object(main, "get_engine", return_value=FakeEngine()):
                response = self.client.post(
                    "/v1/read-label",
                    json=payload,
                    headers={"X-Madero-AI-Key": "expected-secret"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["agents"]["stock"]["duplicate_risk"], "possible_duplicate")
        self.assertEqual(response.json()["agents"]["stock"]["catalog_items_checked"], 1)
        self.assertEqual(response.json()["agents"]["expiry"]["urgency"], "ok_over_30_days")
        self.assertTrue(response.json()["requires_human_confirmation"])

    def test_read_rejects_catalog_larger_than_limit(self):
        payload = {
            **self.payload,
            "existing_products": [{"product": "P", "lot": "L", "expiry_date": "2027-12-25"}] * 151,
        }
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            response = self.client.post(
                "/v1/read-label",
                json=payload,
                headers={"X-Madero-AI-Key": "expected-secret"},
            )
        self.assertEqual(response.status_code, 422)

    def test_read_rejects_unsupported_image_mime_type(self):
        payload = {**self.payload, "mime_type": "image/svg+xml"}
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            response = self.client.post(
                "/v1/read-label",
                json=payload,
                headers={"X-Madero-AI-Key": "expected-secret"},
            )
        self.assertEqual(response.status_code, 422)

    def test_read_rejects_invalid_enhanced_image_before_model_load(self):
        payload = {**self.payload, "enhanced_image_base64": "invalid-base64-content"}
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            response = self.client.post(
                "/v1/read-label",
                json=payload,
                headers={"X-Madero-AI-Key": "expected-secret"},
            )
        self.assertEqual(response.status_code, 422)

    def test_read_returns_all_expected_agent_sections(self):
        with patch.dict(os.environ, {"MADERO_AI_API_KEY": "expected-secret"}):
            with patch.object(main, "get_engine", return_value=FakeEngine()):
                response = self.client.post(
                    "/v1/read-label",
                    json=self.payload,
                    headers={"X-Madero-AI-Key": "expected-secret"},
                )
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertIn("stock", body["agents"])
        self.assertIn("expiry", body["agents"])
        self.assertIn("label_verifier", body["agents"])
        self.assertTrue(body["requires_human_confirmation"])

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
