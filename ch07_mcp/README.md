# Chapter 7: Tools, MCP and A2A
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far; nothing new runs in a container. The
server this chapter starts is a host process on `127.0.0.1:8765`, and the
only new Postgres object is a schema named `audit`. Three packages join
`requirements-v2.txt` (`.venv`): `mcp>=2,<3`, `pydantic-ai-slim[openai,mcp]`
and `sqlglot`.

## Files

| File | Description |
|------|-------------|
| `minimal_server.py` | Listing 7-1: one resource, one tool, one prompt |
| `server.py` | Listing 7-4: the `opspulse-data` MCP server (`ch07` level), seven read-only tools, two resources and a prompt |
| `data.py` | Handlers for the `opspulse-data` server: platform calls, no MCP (includes `count_tickets`) |
| `guard.py` | Listing 7-5: checks one SQL statement before Trino sees it |
| `blocked.json` | The guard's extra blocked columns, written by `ch13_gov/generate_blocked.py` from `governance.policies` |
| `errors.py` | Listing 7-6: typed tool errors, written for the model |
| `audit.py` | Listing 7-8: one row per tool call in `audit.tool_calls`; also holds `file_request` and `audit.change_requests` |
| `preview_ops.py` | Listing 7-10: a change request that asks a person first (a preview of Chapter 11); files a request, deletes nothing |
| `agent.py` | Listing 7-11: the scoreboard agent on PydanticAI and MCP |
| `server_ch05.py` | Listing 7-12: the `ch05` tools over MCP, unchanged, for the parity run |
| `tests/` | `test_guard.py` (Listing 7-7: blocked and allowed SQL), `test_errors.py` (one test per typed error code), `test_server.py` (seven tools; catalog bytes match Chapter 4), `test_agent.py` (trajectory mapping from PydanticAI message parts) |

Listing 7-2 is a `curl` call to `minimal_server.py`, 7-3 compares two tool
descriptions, and 7-9 is a query on Trino's `system.runtime.queries`.

## What the chapter builds

- **One governed server:** the agent reaches the data only through
  `opspulse-data`, which is read-only and owned by the platform.
- **Tool design as an interface:** names, descriptions and error messages
  were revised from the agent's own failed queries.
- **A guard in the tool:** a parsed query, one statement, allowed tables and
  no personal data; typed errors say when to stop.
- **An audit log:** every call lands in `audit.tool_calls` with the agent's
  name.
- **A parity check before trust:** the move from the hand-rolled loop to
  PydanticAI failed parity on classes A, B and G; the governed `ch07` run
  recovered overall pass^3. L1 is met.
- **MCP 2026-07-28:** stateless, one request at a time. The guard still
  lives in the tool, and the identity is a name anyone can claim.
- **Scoreboard levels:** `ch05mcp` (the parity run, Listing 7-13) and
  `ch07` in `scoreboard/levels.yaml`.
