import unittest

from app.tool_catalog import TOOLS, get_tool, resolve_intent, validate_tool_inputs


class ToolCatalogTests(unittest.TestCase):
    def test_catalog_contains_only_read_only_tools(self):
        self.assertEqual(
            set(TOOLS),
            {"classify_expiry", "find_possible_duplicates", "compare_inventory", "summarize_waste"},
        )
        self.assertTrue(all(not tool.writes_data for tool in TOOLS.values()))
        self.assertTrue(all(not tool.requires_human_approval for tool in TOOLS.values()))

    def test_exact_intents_resolve_to_allowlisted_tools(self):
        self.assertEqual(resolve_intent("expiry.classify").name, "classify_expiry")
        self.assertEqual(resolve_intent("inventory.compare_count").name, "compare_inventory")

    def test_unknown_or_free_form_intents_abstain(self):
        self.assertIsNone(resolve_intent("delete inventory"))
        self.assertIsNone(resolve_intent("inventory maybe compare?"))
        self.assertIsNone(get_tool("__import__"))

    def test_input_validation_requires_object_and_required_fields(self):
        self.assertEqual(
            validate_tool_inputs("compare_inventory", {"expected": 5, "counted": 4}),
            {"expected": 5, "counted": 4},
        )
        with self.assertRaises(ValueError):
            validate_tool_inputs("compare_inventory", {"expected": 5})
        with self.assertRaises(ValueError):
            validate_tool_inputs("compare_inventory", ["5", "4"])
        with self.assertRaises(ValueError):
            validate_tool_inputs("arbitrary_sql", {"query": "select 1"})


if __name__ == "__main__":
    unittest.main()
