import base64
import io
import unittest
from datetime import date

from PIL import Image

from app.label_reader import analyse_image, decode_image, extract_fields


class SequenceEngine:
    def __init__(self, results):
        self.results = iter(results)

    def read(self, image):
        return next(self.results)


class LabelReaderTests(unittest.TestCase):
    def test_extracts_expiry_and_lot_only_when_labelled(self):
        result = extract_fields([
            {"text": "HAMBURGUER ARTESANAL", "confidence": 0.99},
            {"text": "LOTE: ABC123", "confidence": 0.98},
            {"text": "VALIDADE: 25/12/2027", "confidence": 0.99},
            {"text": "FABRICAÇÃO: 01/12/2027", "confidence": 0.98},
        ])
        self.assertEqual(result["expiry_date"], "2027-12-25")
        self.assertEqual(result["manufacture_date"], "2027-12-01")
        self.assertEqual(result["lot"], "ABC123")
        self.assertTrue(result["requires_human_confirmation"])

    def test_does_not_guess_unlabelled_date(self):
        result = extract_fields([{"text": "PRODUTO X 25/12/2027", "confidence": 0.99}])
        self.assertIsNone(result["expiry_date"])

    def test_rejects_ambiguous_expiry_dates(self):
        result = extract_fields([
            {"text": "VALIDADE 25/12/2027", "confidence": 0.99},
            {"text": "VALIDADE 26/12/2027", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])

    def test_rejects_impossible_dates(self):
        result = extract_fields([{"text": "VALIDADE 31/02/2027", "confidence": 0.99}])
        self.assertIsNone(result["expiry_date"])

    def test_rejects_manufacture_after_expiry(self):
        result = extract_fields([
            {"text": "VALIDADE 01/01/2027", "confidence": 0.99},
            {"text": "FABRICAÇÃO 02/01/2027", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])
        self.assertIsNone(result["manufacture_date"])

    def test_two_image_variants_agree_on_expiry(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        lines = [{"text": "VALIDADE 25/12/2027", "confidence": 0.99}]
        result = analyse_image(encoded, "image/jpeg", SequenceEngine([lines, lines]), encoded)
        self.assertEqual(result["expiry_date"], "2027-12-25")
        self.assertEqual(result["image_variants_compared"], 2)

    def test_two_image_variants_disagree_and_field_is_rejected(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        first = [{"text": "VALIDADE 25/12/2027", "confidence": 0.99}]
        second = [{"text": "VALIDADE 26/12/2027", "confidence": 0.99}]
        result = analyse_image(encoded, "image/jpeg", SequenceEngine([first, second]), encoded)
        self.assertIsNone(result["expiry_date"])
        self.assertIn("divergiram", result["notes"])

    def test_date_in_iso_format(self):
        result = extract_fields([{"text": "VALIDADE 2027-12-25", "confidence": 0.99}])
        self.assertEqual(result["expiry_date"], "2027-12-25")

    def test_rejects_bad_base64_and_tiny_images(self):
        with self.assertRaises(ValueError):
            decode_image("not-base64", "image/jpeg")
        image = Image.new("RGB", (80, 80), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        with self.assertRaises(ValueError):
            decode_image(encoded, "image/jpeg")

    def test_accepts_valid_image(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        decoded = decode_image(encoded, "image/jpeg")
        self.assertEqual(decoded.size, (640, 480))


if __name__ == "__main__":
    unittest.main()
