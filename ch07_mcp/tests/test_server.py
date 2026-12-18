"""Server shape: seven tools, catalog bytes match Chapter 4."""
from __future__ import annotations

import unittest

from mcp.types import ToolAnnotations

from ch07_mcp.server import READ, mcp
from scoreboard.context import catalog_context


class Server(unittest.TestCase):
    def test_seven_tools(self):
        names = sorted(mcp._tool_manager._tools)
        self.assertEqual(names, [
            "get_lineage", "list_documents", "list_metrics",
            "query_metrics", "read_document", "run_sql",
            "search_catalog",
        ])

    def test_two_resources_and_one_prompt(self):
        resources = list(mcp._resource_manager._resources)
        self.assertIn("opspulse://catalog", resources)
        self.assertIn("opspulse://metrics", resources)
        prompts = list(mcp._prompt_manager._prompts)
        self.assertIn("data_access_policy", prompts)

    def test_read_only_hint_spelling(self):
        self.assertTrue(READ.read_only_hint)
        self.assertEqual(
            ToolAnnotations.model_fields["read_only_hint"].alias,
            "readOnlyHint")

    def test_catalog_resource_matches_ch04_context(self):
        from ch07_mcp.server import catalog
        self.assertEqual(catalog(), catalog_context())
