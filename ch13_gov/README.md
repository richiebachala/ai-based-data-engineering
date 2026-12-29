# Chapter 13: Governance and Security
# Book: AI-Based Data Engineering (Packt)

Adds configuration, not containers. File-based access control and password
authentication each need a Trino restart, password authentication also
needs a TLS certificate, credential vending needs a catalog change and a
Trino restart, and agentgateway runs as a separate process. You already have the MCP SQL guard
(`ch07_mcp/guard.py`), `audit.tool_calls`, traces in `traces.spans` and the
`ticket_injection` drill in `setup/opspulse_drills.py`; the Polaris
principals exist from the platform setup.

## Files

| File | Description |
|------|-------------|
| `policies.sql` | Listing 13-1: the `governance.policies` table in Postgres, one row per principal and table |
| `generate_rules.py` | Listing 13-2: Postgres policies to Trino file-based access control JSON |
| `access-control.json` | Listing 13-3: the generated Trino rules (table privileges per user, and the `contact_email` mask) |
| `trino/` | Listing 13-4: `config.properties` (added lines: password authentication over HTTPS on 8443) and `password-authenticator.properties` (file-based password file) |
| `duckdb_bypass.py` | Listing 13-5: the Chapter 2 DuckDB attach with static keys, no Trino, to show the bypass |
| `generate_blocked.py` | Listing 13-6: writes `ch07_mcp/blocked.json`, the MCP guard's block list, from the same `governance.policies` rows |
| `scan.py` | Listing 13-7: scans tool results before they enter the model |
| `detect.sql` | Listing 13-8: finds tickets matching an "ignore previous instructions" pattern in `raw.support_tickets` |
| `tool_hash.py` | Listing 13-9: hashes tool descriptions so a changed description needs re-approval |
| `sts_probe.py` | Not a listing (13.3): retries Polaris credential vending against RustFS on a throwaway bucket and two throwaway catalogs, prints what was allowed and denied, then removes them |
| `agentgateway.yaml` | Listing 13-10: MCP authorization rules for agentgateway (a deny on `request_ticket_deletion` and an allow-list); not in compose yet |

## What the chapter builds

- **A policy table the CISO can query,** and a generated Trino mask for
  `contact_email`.
- **A password file for every Trino user;** passwords work only over HTTPS.
  They were proven on a second Trino, and the shared stack still runs
  without them.
- **A named bypass:** DuckDB with static keys.
- **Prompt injection:** ticket 1113 is still untrusted text. The
  `ticket_injection` drill plants three payloads written to miss question
  e04's regex, so detection is a scanner on tool results, not a new
  scoreboard class; the fixed pattern catches all eight.
- **MCP controls:** tokens do not pass through, and tool descriptions are
  hashed at approval.
- **EU AI Act obligations** sit on top of traces you can already query.
- L1 and L3 are unchanged.
