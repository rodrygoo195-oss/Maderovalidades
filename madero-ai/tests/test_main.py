import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.main import ReadLabelRequest, _OCR_SLOT, read_label


class OCRConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.payload = ReadLabelRequest(
            image_base64="a" * 32,
            store_code="TEST",
        )

    def test_rejects_second_request_while_ocr_slot_is_busy(self):
        with patch.dict("os.environ", {"MADERO_AI_API_KEY": "test-key"}):
            self.assertTrue(_OCR_SLOT.acquire(blocking=False))
            try:
                with self.assertRaises(HTTPException) as raised:
                    read_label(self.payload, "test-key")
                self.assertEqual(raised.exception.status_code, 429)
            finally:
                _OCR_SLOT.release()

    def test_releases_ocr_slot_after_invalid_image(self):
        with patch.dict("os.environ", {"MADERO_AI_API_KEY": "test-key"}):
            with patch("app.main.decode_image", side_effect=ValueError("invalid image")):
                with self.assertRaises(HTTPException) as raised:
                    read_label(self.payload, "test-key")
            self.assertEqual(raised.exception.status_code, 422)
            self.assertFalse(_OCR_SLOT.locked())


if __name__ == "__main__":
    unittest.main()
