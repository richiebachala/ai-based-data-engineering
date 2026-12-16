"""ch09_coding_agents/anti_patterns.py: SQL mistakes a build accepts."""
import sqlglot
from sqlglot import exp


def find_anti_patterns(sql: str) -> list[str]:
    """Return one message per anti-pattern found in a compiled model."""
    tree = sqlglot.parse_one(sql, read="trino")
    found = []
    for eq in tree.find_all(exp.EQ, exp.NEQ):
        if isinstance(eq.expression, exp.Null):
            found.append("compares with NULL using =; use IS NULL")
    for div in tree.find_all(exp.Div):
        if div.this.find(exp.Count) and div.expression.find(exp.Count):
            found.append("divides two counts: integer division in "
                         "Trino; cast one side to double")
    if any(isinstance(s, exp.Star)
           for sel in tree.find_all(exp.Select)
           for s in sel.expressions):
        found.append("select *: name the columns")
    for u in tree.find_all(exp.Union):
        if u.args.get("distinct"):
            found.append("UNION removes duplicates; use UNION ALL "
                         "unless that is intended")
    return found
