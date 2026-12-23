"""ch10_ingestion/parse_all.py: every contract PDF to JSON, with timing.

Runs in .venv-docling, the only environment with Docling:
    .venv-docling/bin/python -m ch10_ingestion.parse_all
The readers and the load run in .venv and read the JSON.
"""
import json
import resource
import time
from pathlib import Path

from ch10_ingestion.docling_parse import parse

SRC = Path("setup/generated/contracts_pdf")
OUT = Path("setup/generated/contracts_parsed")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for pdf in sorted(SRC.glob("CT-*.pdf")):
        start = time.monotonic()
        parsed = parse(str(pdf))
        parsed["seconds"] = round(time.monotonic() - start, 2)
        (OUT / f"{pdf.stem}.json").write_text(json.dumps(parsed))
        print(f"{pdf.stem} {len(parsed['tables'])} table(s) "
              f"{parsed['seconds']:.1f}s", flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    print(f"peak resident memory {peak:,.0f} MB")  # macOS: bytes


if __name__ == "__main__":
    main()
