import base64
import io
import unittest
from datetime import date

from PIL import Image

from app.label_reader import analyse_image, decode_image, extract_fields


class SequenceEngine:
    def __init__(self, results):
        self.results = iter(results)
        self.calls = 0

    def read(self, image):
        self.calls += 1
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

    def test_does_not_confuse_manufacture_date_with_expiry_when_labels_are_separate(self):
        result = extract_fields([
            {"text": "VALIDADE:", "confidence": 0.99},
            {"text": "FABRICAÇÃO: 01/12/2027", "confidence": 0.99},
            {"text": "25/12/2027", "confidence": 0.99},
        ])
        self.assertEqual(result["manufacture_date"], "2027-12-01")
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

    def test_confident_enhanced_label_uses_one_ocr_pass(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        lines = [
            {"text": "HAMBURGUER ARTESANAL", "confidence": 0.99},
            {"text": "LOTE ABC123", "confidence": 0.98},
            {"text": "VALIDADE 25/12/2027", "confidence": 0.99},
        ]
        engine = SequenceEngine([lines])
        result = analyse_image(encoded, "image/jpeg", engine, encoded)
        self.assertEqual(engine.calls, 1)
        self.assertEqual(result["image_variants_compared"], 1)
        self.assertEqual(result["product"], "HAMBURGUER ARTESANAL")
        self.assertEqual(result["expiry_date"], "2027-12-25")

    def test_original_fallback_recovers_product_with_backend_confidence_cap(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        enhanced = [{"text": "VALIDADE 25/12/2027", "confidence": 0.99}]
        original = [
            {"text": "HAMBURGUER ARTESANAL", "confidence": 0.99},
            {"text": "VALIDADE 25/12/2027", "confidence": 0.99},
        ]
        engine = SequenceEngine([enhanced, original])
        result = analyse_image(encoded, "image/jpeg", engine, encoded)
        self.assertEqual(engine.calls, 2)
        self.assertEqual(result["product"], "HAMBURGUER ARTESANAL")
        self.assertEqual(result["product_confidence"], 0.70)
        self.assertEqual(result["image_variants_compared"], 2)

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

    def test_context_agent_detects_possible_duplicate_after_normalisation(self):
        from app.label_reader import _apply_context_agents
        result = {"product": "HAMBURGUER-ARTESANAL", "lot": "ABC123", "expiry_date": "2027-12-25", "agents": {}}
        catalog = [{"product": "Hamburguer Artesanal", "lot": "abc123", "expiry_date": "2027-12-25"}]
        _apply_context_agents(result, catalog)
        self.assertEqual(result["agents"]["stock"]["duplicate_risk"], "possible_duplicate")
        self.assertEqual(result["agents"]["stock"]["catalog_items_checked"], 1)

    def test_context_agent_does_not_claim_duplicate_without_match(self):
        from app.label_reader import _apply_context_agents
        result = {"product": "HAMBURGUER ARTESANAL", "lot": "ABC123", "expiry_date": "2027-12-25", "agents": {}}
        catalog = [{"product": "QUEIJO MUSSARELA", "lot": "XYZ999", "expiry_date": "2027-12-25"}]
        _apply_context_agents(result, catalog)
        self.assertEqual(result["agents"]["stock"]["duplicate_risk"], "no_match_found")

    def test_context_agent_requires_manual_check_when_catalog_missing(self):
        from app.label_reader import _apply_context_agents
        result = {"product": None, "lot": None, "expiry_date": None, "agents": {}}
        _apply_context_agents(result, None)
        self.assertEqual(result["agents"]["stock"]["duplicate_risk"], "not_assessed")
        self.assertEqual(result["agents"]["expiry"]["urgency"], "requires_date_confirmation")

    def test_context_agent_distinguishes_empty_catalog_from_missing_catalog(self):
        from app.label_reader import _apply_context_agents
        result = {"product": "HAMBURGUER ARTESANAL", "lot": "ABC123", "expiry_date": None, "agents": {}}
        _apply_context_agents(result, [])
        self.assertEqual(result["agents"]["stock"]["duplicate_risk"], "no_match_found")
        self.assertEqual(result["agents"]["stock"]["catalog_items_checked"], 0)

    def test_context_agent_classifies_expired_and_critical_dates(self):
        from datetime import date as RealDate
        from unittest.mock import patch
        from app.label_reader import _apply_context_agents
        class FrozenDate(RealDate):
            @classmethod
            def today(cls):
                return cls(2026, 12, 22)
        expired = {"product": "PRODUTO", "lot": "A123", "expiry_date": "2026-12-21", "agents": {}}
        critical = {"product": "PRODUTO", "lot": "A123", "expiry_date": "2026-12-25", "agents": {}}
        with patch("app.label_reader.date", FrozenDate):
            _apply_context_agents(expired, [])
            _apply_context_agents(critical, [])
        self.assertEqual(expired["agents"]["expiry"]["urgency"], "expired")
        self.assertEqual(expired["agents"]["expiry"]["days_remaining"], -1)
        self.assertEqual(critical["agents"]["expiry"]["urgency"], "critical_0_3_days")
        self.assertEqual(critical["agents"]["expiry"]["days_remaining"], 3)

    def test_context_agent_classifies_warning_windows(self):
        from datetime import date as RealDate
        from unittest.mock import patch
        from app.label_reader import _apply_context_agents
        class FrozenDate(RealDate):
            @classmethod
            def today(cls):
                return cls(2026, 12, 22)
        cases = [
            ("2026-12-26", "warning_4_7_days", 4),
            ("2027-01-21", "upcoming_8_30_days", 30),
            ("2027-01-22", "ok_over_30_days", 31),
        ]
        with patch("app.label_reader.date", FrozenDate):
            for expiry_date, expected, days in cases:
                result = {"product": "PRODUTO", "lot": "A123", "expiry_date": expiry_date, "agents": {}}
                _apply_context_agents(result, [])
                self.assertEqual(result["agents"]["expiry"]["urgency"], expected)
                self.assertEqual(result["agents"]["expiry"]["days_remaining"], days)

    def test_two_variants_reject_single_low_confidence_field(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        low = [{"text": "VALIDADE 25/12/2027", "confidence": 0.80}]
        empty = [{"text": "EMBALAGEM", "confidence": 0.99}]
        result = analyse_image(encoded, "image/jpeg", SequenceEngine([low, empty]), encoded)
        self.assertIsNone(result["expiry_date"])
        self.assertEqual(result["expiry_confidence"], 0.0)

    def test_accepts_legitimate_expiry_year_2050(self):
        result = extract_fields([
            {"text": "CAIXA PETIT GATEAU DOCE DE LEITE", "confidence": 0.99},
            {"text": "VALIDADE 01/01/2050", "confidence": 0.99},
        ])
        self.assertEqual(result["expiry_date"], "2050-01-01")

    def test_rejects_expiry_year_9999(self):
        result = extract_fields([
            {"text": "PRODUTO X", "confidence": 0.99},
            {"text": "VALIDADE 01/01/9999", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])
        self.assertIn("fora da faixa aceita", result["notes"])

    def test_rejects_9999_when_date_is_on_line_after_expiry_label(self):
        result = extract_fields([
            {"text": "VALIDADE:", "confidence": 0.99},
            {"text": "01/01/9999", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])
        self.assertIn("fora da faixa aceita", result["notes"])

    def test_accepts_expiry_year_boundaries(self):
        for raw, expected in [("01/01/2000", "2000-01-01"), ("31/12/9998", "9998-12-31")]:
            with self.subTest(raw=raw):
                result = extract_fields([{"text": f"VALIDADE {raw}", "confidence": 0.99}])
                self.assertEqual(result["expiry_date"], expected)

    def test_rejects_expiry_year_before_2000(self):
        result = extract_fields([
            {"text": "PRODUTO X", "confidence": 0.99},
            {"text": "VALIDADE 01/01/1999", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])
        self.assertIn("fora da faixa aceita", result["notes"])

    def test_product_extraction_skips_madero_brand_and_supplier_fields(self):
        result = extract_fields([
            {"text": "MADERO", "confidence": 0.99},
            {"text": "FORN: GRAFICA TUCIAL", "confidence": 0.99},
            {"text": "COD: 10603115014600", "confidence": 0.99},
            {"text": "CAIXA PARA PETIT GATEAU DOCE DE LEITE 250 UN FD", "confidence": 0.98},
            {"text": "LOTE: 080626", "confidence": 0.99},
            {"text": "VALIDADE: 01/01/2050", "confidence": 0.99},
        ])
        self.assertEqual(result["product"], "CAIXA PARA PETIT GATEAU DOCE DE LEITE 250 UN FD")
        self.assertEqual(result["lot"], "080626")
        self.assertEqual(result["expiry_date"], "2050-01-01")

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

    def test_rejects_oversized_image_before_pixel_decode(self):
        image = Image.new("RGB", (5000, 5000), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        with self.assertRaisesRegex(ValueError, "Resolução acima"):
            decode_image(encoded, "image/jpeg")

    def test_short_lot_label_requires_separator_to_avoid_false_positive(self):
        result = extract_fields([
            {"text": "LIMPEZA 123", "confidence": 0.99},
            {"text": "L: ABC123", "confidence": 0.99},
        ])
        self.assertEqual(result["lot"], "ABC123")

    def test_accepts_valid_image(self):
        image = Image.new("RGB", (640, 480), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        encoded = base64.b64encode(buffer.getvalue()).decode()
        decoded = decode_image(encoded, "image/jpeg")
        self.assertEqual(decoded.size, (640, 480))


if __name__ == "__main__":
    unittest.main()
