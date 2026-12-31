# Chapter 10: AI-Native Ingestion and Documentation
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far (Trino over Iceberg in Polaris, Postgres,
dbt Core with dbt-trino, Gemma 4 12B on Ollama); the default compose
services are enough, because the lineage receiver is one of them. Docling
pulls in PyTorch, so it gets its own `.venv-docling` (pinned in
`requirements-docling.txt`; the listings target Docling 2.159, 1.4 GB on
disk plus about 1 GB of models downloaded on first use). Two new schemas
hold what this chapter loads: `ingest` for documents and `stream` for the
live feed.

## Files

| File | Description |
|------|-------------|
| `profile.py` | Listing 10-1: one query profiles every column of a table (rows, distinct, `null_pct`, values) |
| `anomalies.py` | Listing 10-2: rules over a profile that flag what a person should look at |
| `summary.py` | Listing 10-3: Gemma writes a three-sentence summary of the anomaly list |
| `stream.py` | Listing 10-4: idempotent micro-batch writer into the `stream` schema, deduped on `event_id`; `guarded` is `replay` behind a breaker |
| `breaker.py` | Listing 10-5: a circuit breaker that stops calling a service that is down, then probes |
| `batches.py` | Listing 10-6: what batch size does to an Iceberg table (commit time and data-file count) |
| `docling_parse.py` | Listing 10-7: a PDF to tables and text, each table kept with its page and position |
| `docling_ocr.py` | A scanned contract through OCR, checked against the digital parse |
| `parse_all.py` | Every contract PDF to JSON, with timing; runs in `.venv-docling`, the readers and load run in `.venv` |
| `contract.py` | Listing 10-8: the typed `Contract` record both readers fill |
| `extract.py` | Listing 10-9: two readers that must agree, and the accept or quarantine decision |
| `load_contracts.py` | Decides each parsed contract (Listing 10-9), replaces `ingest.contracts` and `ingest.review_queue`, emits one lineage event |
| `report.py` | Decides every parsed contract `runs` times and grades accepted rows field by field against `contracts_manifest.csv` |
| `review.py` | A person settles a quarantined contract: shows each disputed field with its clause sentence, `--take` fills the field |
| `ticket_audit.py` | Listing 10-12: the firmware-rollback rule against a model |
| `audit_run.py` | The seeded 120-ticket stratified audit that runs `ticket_audit.py` |
| `describe.py` | Listing 10-13: proposes descriptions and personal-data tags for a model's columns |
| `patch_docs.py` | Turns a proposal into a patch for a person to `git apply`; nothing is applied |
| `lineage.py` | Listing 10-14: one OpenLineage event per load, posted to the lineage receiver |
| `tests/` | `test_anomalies.py` (profile rules), `test_breaker.py` (opens after 3 faults, probes, closes), `test_stream.py` (one upsert per batch; waits out an outage) |

Listing 10-10 is `opspulse_dbt/models/staging/stg_contracts.yml`, 10-11 is
`stg_support_tickets.sql` beside it, and 10-15 is the class D run at `ch10`.

## What the chapter builds

- **Profiling:** one query per table, rules that warn, and a short summary
  a data owner can read in ten seconds.
- **Streaming ingestion:** idempotent micro-batches behind a circuit
  breaker, and a measurement of batch size against file count.
- **Documents:** 18 contracts parsed with Docling (16 contracts plus two
  planted ones whose terms table and clause text disagree).
- **Two readers and a review queue:** over three runs of all 18 contracts,
  45 decisions accepted, 9 quarantined, 0 accepted and wrong; the planted
  pair went to quarantine 6 of 6 times.
- **A ticket question as a tested column:** `mentions_firmware_rollback`;
  the audit agreed on 115 of 120 tickets.
- **Documentation proposals:** descriptions and tags as a patch for a
  person, and an OpenLineage event for `ingest.contracts`.
- **Scoreboard level:** `ch10` in `scoreboard/levels.yaml` is `ch05` plus
  `stg_contracts` and the `mentions_firmware_rollback` column; the agent,
  prompt and model are unchanged. The agent stays at L0.
