"""Regression fixtures based on the two real Madero labels supplied for QA.

These tests exercise deterministic field extraction from OCR text. They do not
claim that an OCR engine has successfully recognized the photographs.
"""
import unittest

from app.label_reader import extract_fields


class RealMaderoLabelFixtureTests(unittest.TestCase):
    def test_lettuce_label_fields_are_extracted_from_labelled_lines(self):
        result = extract_fields([
            {"text": "MADERO", "confidence": 0.99},
            {"text": "LOTE: 151226-1T", "confidence": 0.98},
            {"text": "VALIDADE: 24/11/2027", "confidence": 0.99},
            {"text": "QTDE: 1,0000", "confidence": 0.98},
            {"text": "UN: CX", "confidence": 0.98},
            {"text": "FORN: ANTONIO", "confidence": 0.98},
            {"text": "COD.: 10602138000400", "confidence": 0.99},
            {"text": "ALFACE AMERICANA 5 KG - CX", "confidence": 0.98},
            {"text": "DT RECEBIMENTO: 15/12/2026", "confidence": 0.99},
        ])
        self.assertEqual(result["lot"], "151226-1T")
        self.assertEqual(result["expiry_date"], "2027-11-24")
        self.assertEqual(result["product"], "ALFACE AMERICANA 5 KG - CX")
        self.assertEqual(result["quantity"], 1.0)
        self.assertEqual(result["quantity_confidence"], 0.98)
        self.assertEqual(result["unit"], "CX")
        self.assertEqual(result["unit_confidence"], 0.98)
        self.assertEqual(result["product_code"], "10602138000400")
        self.assertEqual(result["supplier"], "ANTONIO")
        self.assertNotEqual(result["expiry_date"], "2026-12-15")

    def test_brioche_label_does_not_use_manufacture_date_as_expiry(self):
        result = extract_fields([
            {"text": "DATA FABRICACAO 16/11/2026", "confidence": 0.99},
            {"text": "DATA VALIDADE 16/03/2027", "confidence": 0.99},
            {"text": "LOTE: 24273801001", "confidence": 0.98},
            {"text": "QTDE: 1,0000", "confidence": 0.98},
            {"text": "UN: CX", "confidence": 0.98},
            {"text": "SEMANA: 47", "confidence": 0.98},
            {"text": "COD.: 10401240008600", "confidence": 0.99},
            {"text": "PAO BRIOCHE CORTADO 75 UN - CX", "confidence": 0.98},
            {"text": "DT APONT: 16/11/2026", "confidence": 0.99},
        ])
        self.assertEqual(result["lot"], "24273801001")
        self.assertEqual(result["expiry_date"], "2027-03-16")
        self.assertEqual(result["manufacture_date"], "2026-11-16")
        self.assertEqual(result["product"], "PAO BRIOCHE CORTADO 75 UN - CX")
        self.assertEqual(result["quantity"], 1.0)
        self.assertEqual(result["unit"], "CX")
        self.assertEqual(result["product_code"], "10401240008600")

    def test_two_expiry_candidates_are_rejected_instead_of_guessed(self):
        result = extract_fields([
            {"text": "VALIDADE: 16/03/2027", "confidence": 0.99},
            {"text": "DATA VALIDADE 16/05/2027", "confidence": 0.99},
        ])
        self.assertIsNone(result["expiry_date"])
        self.assertIn("Validade não identificada", result["notes"])


if __name__ == "__main__":
    unittest.main()
