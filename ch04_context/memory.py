"""Section 4.6: episodic memory in one Postgres table, recalled with SQL.

    .venv/bin/python -m ch04_context.memory   # store two, recall one
"""

import psycopg

DSN = "postgresql://opspulse:opspulse@localhost:5432/opspulse"

DDL = """
CREATE TABLE IF NOT EXISTS context.agent_memory (
    id         bigserial PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    question   text NOT NULL,
    answer     text NOT NULL,     -- after a correction, the right one
    definition text,              -- the rule the agent applied
    outcome    text NOT NULL      -- confirmed, corrected or unknown
               CHECK (outcome IN ('confirmed', 'corrected', 'unknown')),
    tsv        tsvector GENERATED ALWAYS AS
               (to_tsvector('english', question)) STORED
);
"""


def remember(conn, question: str, answer: str, definition: str,
             outcome: str = "unknown") -> None:
    conn.execute(DDL)
    conn.execute(
        "INSERT INTO context.agent_memory "
        "(question, answer, definition, outcome) VALUES (%s, %s, %s, %s)",
        (question, answer, definition, outcome))


def recall(conn, question: str, limit: int = 3) -> list[tuple]:
    """Past answers that share words with the question, best match
    first; answers nobody checked are never recalled."""
    return conn.execute("""
        WITH q AS (SELECT replace(plainto_tsquery('english', %(q)s)::text,
                                  '&', '|')::tsquery AS any_word)
        SELECT question, answer, definition, outcome
        FROM context.agent_memory, q
        WHERE tsv @@ q.any_word AND outcome <> 'unknown'
        ORDER BY ts_rank(tsv, q.any_word) DESC,
                 outcome = 'confirmed' DESC, created_at DESC
        LIMIT %(n)s
    """, {"q": question, "n": limit}).fetchall()


if __name__ == "__main__":
    with psycopg.connect(DSN) as conn:
        remember(conn, "How many paying customers do we have?", "8319",
                 "finance: a PAID order since 2026-04-01", "confirmed")
        remember(conn, "How many customers paid in EMEA?", "2080",
                 "finance, region = EMEA", "corrected")
        for row in recall(conn, "paying customers in APAC"):
            print(row)
        conn.rollback()   # demo only: leave the table empty
