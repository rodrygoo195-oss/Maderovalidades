import unittest
from unittest.mock import patch

from app.product_matcher import identify_product, group_compatible_receipts


class ProductMatcherTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            {"product": "ALFACE AMERICANA 5 KG - CX", "sku": "10602138000400", "unit": "CX"},
            {"product": "PAO BRIOCHE CORTADO 75 UN - CX", "sku": "10401240008600", "unit": "CX"},
        ]

    def test_matches_official_catalog_by_product_code(self):
        result = identify_product("ALFACE AMERICANA", "10602138000400", "", self.catalog)
        self.assertEqual(result["status"], "matched_exact")
        self.assertEqual(result["matched_product"], "ALFACE AMERICANA 5 KG - CX")
        self.assertEqual(result["method"], "product_code")

    def test_matches_normalized_name_without_accents(self):
        result = identify_product("PAO BRIOCHE CORTADO 75 UN - CX", None, "", self.catalog)
        self.assertEqual(result["status"], "matched_exact")
        self.assertEqual(result["sku"], "10401240008600")

    def test_uncertain_product_requires_human_review(self):
        result = identify_product("ALFACE OU COUVE", None, "ALFACE OU COUVE", self.catalog,
                                  local_ai_url="")
        self.assertEqual(result["status"], "manual_review")
        self.assertIsNone(result["sku"])

    def test_model_cannot_invent_catalog_item(self):
        with patch("app.product_matcher._ollama_pick", return_value=None):
            result = identify_product("PRODUTO NOVO", None, "PRODUTO NOVO", self.catalog,
                                      local_ai_url="http://ollama:11434")
        self.assertEqual(result["status"], "manual_review")

    def test_local_ai_choice_is_accepted_only_when_candidate_is_allowlisted(self):
        with patch("app.product_matcher._ollama_pick", return_value={
            "candidate": self.catalog[1], "confidence": 0.91
        }):
            result = identify_product("BRIOCHE", None, "BRIOCHE", self.catalog,
                                      local_ai_url="http://ollama:11434")
        self.assertEqual(result["status"], "matched_ai")
        self.assertEqual(result["sku"], "10401240008600")

    def test_empty_catalog_does_not_guess(self):
        result = identify_product("ALFACE", None, "ALFACE", [])
        self.assertEqual(result["status"], "catalog_empty")
        self.assertIsNone(result["matched_product"])


class ReceiptGroupingTests(unittest.TestCase):
    def test_groups_same_product_unit_and_preserves_different_lots(self):
        grouped = group_compatible_receipts([
            {"product": "Alface americana", "sku": "1060", "unit": "CX", "quantity": 1,
             "lot": "L001", "expiry_date": "2027-11-24"},
            {"product": "Alface americana", "sku": "1060", "unit": "CX", "quantity": 2,
             "lot": "L002", "expiry_date": "2027-12-01"},
        ])
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["total_quantity"], "3")
        self.assertEqual(grouped[0]["lot_count"], 2)
        self.assertEqual([lot["lot"] for lot in grouped[0]["lots"]], ["L001", "L002"])
        self.assertEqual([lot["quantity"] for lot in grouped[0]["lots"]], ["1", "2"])

    def test_does_not_group_different_units(self):
        grouped = group_compatible_receipts([
            {"product": "Queijo", "unit": "KG", "quantity": 1, "lot": "A"},
            {"product": "Queijo", "unit": "CX", "quantity": 1, "lot": "B"},
        ])
        self.assertEqual(len(grouped), 2)

    def test_does_not_group_different_products(self):
        grouped = group_compatible_receipts([
            {"product": "Alface", "unit": "CX", "quantity": 1, "lot": "A"},
            {"product": "Couve", "unit": "CX", "quantity": 1, "lot": "B"},
        ])
        self.assertEqual(len(grouped), 2)

    def test_rejects_invalid_quantity(self):
        with self.assertRaises(ValueError):
            group_compatible_receipts([
                {"product": "Alface", "unit": "CX", "quantity": 0, "lot": "A"}
            ])


if __name__ == "__main__":
    unittest.main()
