"""ch10_ingestion/lineage.py: one OpenLineage event per load."""
import datetime as dt
import uuid

import requests

RECEIVER = "http://localhost:15000/api/v1/lineage"


def emit() -> None:
    event = {
        "eventType": "COMPLETE",
        "eventTime": dt.datetime.now(dt.timezone.utc).isoformat(),
        "producer": "https://opspulse.example/ch10_ingestion",
        "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json"
                     "#/$defs/RunEvent",
        "run": {"runId": str(uuid.uuid4())},
        "job": {"namespace": "opspulse", "name": "load_contracts"},
        "inputs": [{"namespace": "file", "name": "contracts_pdf"}],
        "outputs": [{"namespace": "trino://opspulse",
                     "name": "ingest.contracts"}],
    }
    requests.post(RECEIVER, json=event, timeout=10).raise_for_status()
