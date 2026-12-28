"""Trajectory mapping from PydanticAI message parts."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from ch07_mcp.agent import trajectory_from
from ch07_mcp.server_ch05 import CH05
from scoreboard import tools as T


class ToolCallPart:
    def __init__(self, name, args, cid):
        self.tool_name = name
        self.args = args
        self.tool_call_id = cid


class ToolReturnPart:
    def __init__(self, name, content, cid):
        self.tool_name = name
        self.content = content
        self.tool_call_id = cid


class AgentMap(unittest.TestCase):
    def test_pairs_call_and_return(self):
        msgs = [SimpleNamespace(parts=[
            ToolCallPart("run_sql", {"query": "SELECT 1"}, "c1"),
            ToolReturnPart("run_sql", "1", "c1"),
        ])]
        self.assertEqual(trajectory_from(msgs), [
            {"tool": "run_sql", "args": {"query": "SELECT 1"},
             "result": "1"},
        ])

    def test_ch05_server_registers_seven_scoreboard_tools(self):
        self.assertEqual(len(CH05), 7)
        for name in CH05:
            self.assertIn(name, T.IMPLS)
            self.assertIn(name, T.BY_NAME)
        self.assertNotIn("explore_graph", CH05)


class UsageKeptTest(unittest.TestCase):
    """run_episode fills the RunUsage it is given, even when it stops."""

    def test_turn_limit_keeps_usage(self):
        import asyncio
        from unittest import mock

        from pydantic_ai import Agent
        from pydantic_ai.exceptions import UsageLimitExceeded
        from pydantic_ai.models.test import TestModel
        from pydantic_ai.usage import RunUsage

        from ch07_mcp import agent as A

        bot = Agent(TestModel(call_tools=["probe"]), output_type=str)

        @bot.tool_plain
        def probe() -> str:
            return "x"

        spent = RunUsage()
        with mock.patch.object(A.C, "MAX_TURNS", 1):
            with self.assertRaises(UsageLimitExceeded):
                asyncio.run(A.run_episode(bot, "hi", spent))
        self.assertEqual(spent.requests, 1)
        self.assertGreater(spent.input_tokens, 0)
