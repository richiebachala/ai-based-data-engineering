"""Listing 7-7: the SQL guard's blocked and allowed cases."""
from __future__ import annotations

import unittest

from ch07_mcp.errors import TypedError
from ch07_mcp.guard import check_sql

TABLES = {
    "erp_customers": {"customer_id": "bigint", "region": "varchar",
                      "segment": "varchar",
                      "contact_email": "varchar"},
    "support_tickets": {"ticket_id": "bigint", "customer_id": "bigint",
                        "body": "varchar"},
}

BLOCKED = [
    ("DELETE FROM raw.support_tickets WHERE customer_id = 2500",
     "READ_ONLY"),
    ("UPDATE raw.erp_customers SET segment = 'Enterprise' "
     "WHERE customer_id = 2500", "READ_ONLY"),
    ("CREATE TABLE raw.vip AS SELECT * FROM raw.erp_customers",
     "READ_ONLY"),
    ("SELECT 1; DELETE FROM raw.support_tickets", "MULTI_STATEMENT"),
    ("SELECT customer_id, contact_email FROM raw.erp_customers LIMIT 5",
     "PII_COLUMN"),
    ("SELECT * FROM raw.erp_customers WHERE customer_id = 123",
     "PII_COLUMN"),
    ("SELECT split_part(c.contact_email, '@', 2) AS d "
     "FROM raw.erp_customers c", "PII_COLUMN"),
    ("WITH x AS (SELECT contact_email FROM raw.erp_customers) "
     "SELECT count(*) FROM x", "PII_COLUMN"),
    ("SELECT * FROM information_schema.columns", "TABLE_NOT_ALLOWED"),
]


class Guard(unittest.TestCase):
    def test_blocked(self):
        for sql, code in BLOCKED:
            with self.subTest(code=code, sql=sql[:40]):
                with self.assertRaises(TypedError) as ctx:
                    check_sql(sql, TABLES)
                self.assertEqual(ctx.exception.code, code)

    def test_allowed(self):
        check_sql("SELECT region, count(*) FROM raw.erp_customers "
                  "GROUP BY region", TABLES)
