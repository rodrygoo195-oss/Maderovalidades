"""2,000 deterministic synthetic label regression tests; never writes stock."""
import unittest

from app.label_reader import extract_fields
from generate_synthetic_labels import build_cases


class SyntheticTwoThousandLabelTests(unittest.TestCase):
    def test_all_two_thousand_synthetic_labels(self):
        cases = build_cases()
        self.assertEqual(len(cases), 2000)
        parsed = 0
        manual_review = 0
        for case in cases:
            with self.subTest(label=case["id"]):
                result = extract_fields(case["lines"])
                self.assertEqual(result["lot"], case["expected_lot"])
                self.assertEqual(result["product"], case["expected_product"])
                self.assertEqual(result["quantity"], 1.0)
                self.assertEqual(result["unit"], "CX")
                self.assertEqual(result["product_code"], str(10000000000000 + int(case["id"].split("-")[1]) - 1))
                self.assertTrue(result["requires_human_confirmation"])
                if case["expected_status"] == "parsed":
                    self.assertEqual(result["expiry_date"], case["expected_expiry"])
                    parsed += 1
                else:
                    self.assertIsNone(result["expiry_date"])
                    self.assertIn("Validade não identificada", result["notes"])
                    manual_review += 1
        self.assertEqual(parsed, 1600)
        self.assertEqual(manual_review, 400)


if __name__ == "__main__":
    unittest.main()
