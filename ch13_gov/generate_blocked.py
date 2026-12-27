"""ch13_gov/generate_blocked.py: the MCP guard's block list, from the
same governance.policies rows as the Trino rules file."""
import json
from pathlib import Path

import psycopg

from ch13_gov.generate_rules import DSN

OUT = Path(__file__).parents[1] / "ch07_mcp" / "blocked.json"


def load_blocked() -> list[list[str]]:
    """Every raw column the policies mask or deny, as [table, column]."""
    with psycopg.connect(DSN) as pg:
        rows = pg.execute(
            "SELECT DISTINCT table_name, col_name FROM governance.policies "
            "WHERE schema_name = 'raw' AND col_name IS NOT NULL "
            "ORDER BY 1, 2").fetchall()
    return [[t, c] for t, c in rows]


if __name__ == "__main__":
    pairs = load_blocked()
    OUT.write_text(json.dumps(pairs, indent=2) + "\n")
    print(f"wrote {len(pairs)} blocked column(s) to {OUT.name}: {pairs}")
