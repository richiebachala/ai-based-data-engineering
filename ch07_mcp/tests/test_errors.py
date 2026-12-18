"""One unit test per TypedError code."""
from __future__ import annotations

import unittest

from ch07_mcp.errors import NEXT, TypedError, engine_error


class Errors(unittest.TestCase):
    def test_every_code_names_the_next_step(self):
        for code, nxt in NEXT.items():
            err = TypedError(code, "detail")
            self.assertEqual(err.code, code)
            self.assertIn(code, str(err))
            self.assertIn("detail", str(err))
            self.assertIn(nxt, str(err))

    def test_engine_error_adds_date_hint(self):
        err = engine_error("Cannot apply operator: date <= varchar(10)")
        self.assertEqual(err.code, "ENGINE_ERROR")
        self.assertIn("DATE", str(err))

    def test_engine_error_adds_ilike_hint(self):
        err = engine_error("line 1: mismatched input 'ILIKE'")
        self.assertIn("ILIKE", str(err))
        self.assertIn("lower", str(err))
