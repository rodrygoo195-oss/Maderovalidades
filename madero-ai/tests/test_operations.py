import unittest
from datetime import date

from app.operations import (
    classify_expiry,
    compare_inventory,
    find_possible_duplicates,
    summarize_waste,
)


class OperationalToolsTests(unittest.TestCase):
    def test_expiry_windows_are_deterministic(self):
        today = date(2026, 12, 22)
        cases = [
            ("2026-12-21", "expired", -1),
            ("2026-12-25", "critical_0_3_days", 3),
            ("2026-12-26", "warning_4_7_days", 4),
            ("2027-01-21", "upcoming_8_30_days", 30),
            ("2027-01-22", "ok_over_30_days", 31),
        ]
        for expiry, urgency, days in cases:
            result = classify_expiry(expiry, today)
            self.assertEqual((result["urgency"], result["days_remaining"]), (urgency, days))

    def test_expiry_rejects_invalid_date(self):
        with self.assertRaises(ValueError):
            classify_expiry("31/12/2027", date(2026, 12, 22))

    def test_duplicate_detection_normalises_product_and_lot(self):
        result = find_possible_duplicates(
            "Hambúrguer-Artesanal", "abc-123",
            [{"product": "HAMBÚRGUER ARTESANAL", "lot": "ABC123", "expiry_date": "2027-01-01"}],
        )
        self.assertEqual(result["status"], "possible_duplicate")
        self.assertEqual(result["items_checked"], 1)

    def test_duplicate_detection_does_not_match_product_only(self):
        result = find_possible_duplicates(
            "Produto A", "LOTE2", [{"product": "Produto A", "lot": "LOTE1"}]
        )
        self.assertEqual(result["status"], "no_match_found")

    def test_duplicate_detection_rejects_oversized_catalog(self):
        with self.assertRaises(ValueError):
            find_possible_duplicates("A", "B", [{}] * 151)

    def test_inventory_variance_shortage_surplus_and_zero_baseline(self):
        self.assertEqual(compare_inventory(10, 8)["status"], "shortage")
        self.assertEqual(compare_inventory(10, 12)["status"], "surplus")
        self.assertEqual(compare_inventory(10, 10)["variance_percent"], "0.00")
        self.assertIsNone(compare_inventory(0, 2)["variance_percent"])

    def test_inventory_rejects_negative_and_non_finite_values(self):
        for expected, counted in [(-1, 0), (1, -1), ("NaN", 1), ("Infinity", 2)]:
            with self.subTest(expected=expected, counted=counted):
                with self.assertRaises(ValueError):
                    compare_inventory(expected, counted)

    def test_waste_summary_aggregates_quantity_and_cost_by_reason(self):
        result = summarize_waste([
            {"reason": "Erro de preparo", "quantity": "2", "cost": "15.50"},
            {"reason": "Erro de preparo", "quantity": "1", "cost": "7.25"},
            {"reason": "Vencimento", "quantity": "3", "cost": "12.00"},
        ])
        self.assertEqual(result["total_quantity"], "6")
        self.assertEqual(result["total_cost"], "34.75")
        self.assertEqual(result["by_reason"][0]["reason"], "Erro de preparo")

    def test_waste_rejects_missing_reason_and_negative_cost(self):
        with self.assertRaises(ValueError):
            summarize_waste([{"quantity": 1, "cost": 2}])
        with self.assertRaises(ValueError):
            summarize_waste([{"reason": "A", "quantity": 1, "cost": -2}])


if __name__ == "__main__":
    unittest.main()
