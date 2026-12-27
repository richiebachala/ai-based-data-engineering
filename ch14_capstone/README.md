# Chapter 14: Capstone — The AI-Native Platform
# Book: AI-Based Data Engineering (Packt)

The full stack built so far, with the policy table and traces in Postgres.
Do not start a new compose profile for this chapter. The L4 keys stay out
of `scoreboard/gates.yaml` until the checker reads them.

## Files

| File | Description |
|------|-------------|
| `gates_l4.yaml` | Listing 14-3: the intended L4 gate, inheriting L3, with `budget_exceeded`, `policy_violations` and `unaudited_writes` all at 0. Do not merge it into `scoreboard/gates.py` while a chain is running |
| `vendor_adapter.py` | Listing 14-4: points the existing grader at any OpenAI-compatible `base_url` so a vendor's agent answers the same 60 questions. Does not grant L1; dry-run only |
| `registry.sql` | Listing 14-5: `governance.components`, one row per deployed agent with a `risk_class` (minimal, limited, high), in the same Postgres as policies and traces |

Listing 14-1 (the compose profiles) is `platform/compose.yaml`; Listing 14-2
is `.github/workflows/gate.yml`.

## What the chapter builds

- **One company number:** 8,319 active customers, owned by finance,
  computed by MetricFlow and asked through MCP. The four team counts stay
  in the catalog under their own names.
- **The Chapter 1 contrast:** the first agent answered 15,274 with nothing
  in the reply that the four definitions existed.
- **L4 as a gate:** three zeros in a file the checker does not read yet;
  today L4 prints `not met: needs L2`.
- **The scoreboard as a required check** and as the way to score a vendor's
  agent; one that cannot sit on the sixty questions is a demo.
- **Accountability:** a registry, with a named engineer who owns the
  number the CFO hears.
- The agent is still Gemma 4 12B; the platform changed, not the model.
