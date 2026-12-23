"""ch10_ingestion/patch_docs.py: a proposal as a patch for a person.

    python -m ch10_ingestion.patch_docs proposal.json \\
        opspulse_dbt/models/staging/stg_contracts.yml > tags.patch
Adds `meta: {pii: ...}` under each proposed column and a description
where the column has none. Nothing is applied: the owner reads the patch
and runs `git apply`.
"""
import difflib
import json
import re
import sys
from pathlib import Path


def patched(text: str, columns: list[dict]) -> str:
    out, lines = [], text.splitlines()
    want = {c["name"]: c for c in columns}
    for i, line in enumerate(lines):
        out.append(line)
        m = re.match(r"^(\s*)- name: (\w+)\s*$", line)
        if not m or m.group(2) not in want:
            continue
        pad, c = m.group(1) + "  ", want[m.group(2)]
        block = []
        for nxt in lines[i + 1:]:
            if re.match(rf"^{pad}\S", nxt):
                block.append(nxt)
            elif nxt.strip() and not nxt.startswith(pad + " "):
                break
        if not any(b.strip().startswith("description:") for b in block):
            out.append(f"{pad}description: {c['description']}")
        out.append(f"{pad}meta: {{pii: {c['pii']}}}")
    return "\n".join(out) + "\n"


def main(proposal: str, yml: str) -> None:
    cols = json.loads(Path(proposal).read_text())["columns"]
    old = Path(yml).read_text()
    sys.stdout.writelines(difflib.unified_diff(
        old.splitlines(True), patched(old, cols).splitlines(True),
        f"a/{yml}", f"b/{yml}"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
