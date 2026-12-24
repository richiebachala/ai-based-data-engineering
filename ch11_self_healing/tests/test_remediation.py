"""Planted tests for the fix shape and the write server's refusals.

    python -m unittest ch11_self_healing.tests.test_remediation
The server tests need the shared Postgres; they touch no Trino table.
"""
import unittest
import uuid

import psycopg
from pydantic import ValidationError

from ch11_self_healing.remediation import Remediation
from scoreboard import config as C

FIX = {"incident_id": "test", "target": "raw_drill.iot_telemetry",
       "evidence": "SELECT ...", "confidence": 0.9}


class FixShape(unittest.TestCase):
    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValidationError):
            Remediation(kind="drop_table", **FIX)

    def test_backfill_needs_days(self):
        with self.assertRaises(ValidationError):
            Remediation(kind="backfill_partition", **FIX)

    def test_unsure_write_becomes_page(self):
        fix = Remediation(kind="backfill_partition", days=["2026-06-29"],
                          **{**FIX, "confidence": 0.6})
        self.assertEqual(fix.kind, "page_owner")


def pg_up() -> bool:
    try:
        psycopg.connect(C.PG_DSN, connect_timeout=2).close()
        return True
    except psycopg.OperationalError:
        return False


@unittest.skipUnless(pg_up(), "needs the shared Postgres")
class ServerRefuses(unittest.TestCase):
    def setUp(self):
        from ch07_mcp import audit
        from ch11_self_healing import changes, ops_server
        changes.ensure_schema()
        self.ops, self.changes = ops_server, changes
        fix = Remediation(kind="backfill_partition",
                          days=["2026-06-29"], **FIX)
        self.ref = audit.file_request(fix.kind, fix.model_dump())

    def tearDown(self):
        with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
            pg.execute("DELETE FROM audit.approvals WHERE ref = %s",
                       (self.ref,))
            pg.execute("DELETE FROM audit.change_requests WHERE ref = %s",
                       (self.ref,))

    def test_pending_apply_refused(self):
        self.assertTrue(self.ops.apply_change(self.ref)
                        .startswith("Refused"))

    def test_unknown_ref_refused(self):
        self.assertTrue(self.ops.apply_change(str(uuid.uuid4()))
                        .startswith("Refused"))
        self.assertTrue(self.ops.apply_change("not-a-ref")
                        .startswith("Refused"))

    def test_second_apply_runs_nothing(self):
        self.changes.record_decision(self.ref, "approve", "test", "t")
        self.changes.mark_applied(self.ref, 1, 2)
        self.assertTrue(self.ops.apply_change(self.ref)
                        .startswith("Already applied"))

    def test_deny_wins(self):
        got = self.changes.record_decision(self.ref, "deny", "freeze", "t")
        self.assertEqual(got["status"], "denied")
        got = self.changes.record_decision(self.ref, "approve", "x", "u")
        self.assertEqual(got["status"], "denied")


if __name__ == "__main__":
    unittest.main()
