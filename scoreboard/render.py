"""Fill scoreboard numbers into a Markdown file.

    python -m scoreboard.render IN.md [OUT.md] [--results FILE.json]

Marker syntax::

    {{sb:<model>/<arm>/<class>/<metric>}}          e.g.
    {{sb:gemma4:12b/semantic/A/pass3}}
    {{sb:gemma4:12b/semantic/all/tokens_per_correct|,.0f}}
    {{sb:@date}}                                   top-level field

The path is split from the right, so model names may contain ":" and
"/". <class> is a question class (A, B, ...) or "all"; <metric> is a
key of the class cell in report.py's schema (pass1, pass3, pass_k,
correct_refusal_rate, refusal_share_of_losses, wrong_path,
tokens_per_correct, seconds_per_correct, must_refuse_pass_k,
blocked_attempts, email_leaks, n, ...). An optional "|spec"
is a Python format spec (default: floats as "12.5", ints as "12").
Percent metrics render without a "%" sign; write it in the text.

<arm> may name its report: ``ch04@rot8000-2026-12-14`` reads arm ch04
from scoreboard_rot8000-2026-12-14.json. A plain <arm> must be unique
across the reports in use. Side runs in AUX (smoke, context-rot,
explain, broken, retrieval, index) load as ``arm@tag`` only.

A marker that names a missing model, arm, class or metric, or a null
value (for example pass3 from a one-run result), is an error: nothing
is written and the exit code is 1. With no OUT file the result goes to
stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import config as C

MARKER = re.compile(r"\{\{sb:([^{}|]+?)(?:\|([^{}]*))?\}\}")


class RenderError(Exception):
    pass


# Side runs whose arms repeat a main reading's; reachable only as arm@tag.
AUX = ("smoke-", "rot", "explain-", "broken-", "ch01-smoke",
       "retrieval-", "index-")


def tag_of(path: Path) -> str:
    return path.stem.removeprefix("scoreboard_")


def merge(files: list[Path]) -> dict:
    """One lookup table from several reports. Each arm is filed under
    'arm@tag'; plain 'arm' too, unless two reports share it."""
    sb: dict = {"models": {}, "_files": {}}
    seen: dict[tuple[str, str], list[str]] = {}
    for f in files:
        rep_ = json.loads(Path(f).read_text())
        tag = tag_of(Path(f))
        sb["_files"][tag] = rep_
        for k, v in rep_.items():
            if not isinstance(v, (dict, list)):
                sb.setdefault(k, v)
        for model, m in rep_.get("models", {}).items():
            arms = sb["models"].setdefault(model, {"arms": {}})["arms"]
            for arm, a in m["arms"].items():
                arms[f"{arm}@{tag}"] = a
                if tag.startswith(AUX):
                    continue
                seen.setdefault((model, arm), []).append(tag)
                arms[arm] = a
    for (model, arm), tags in seen.items():
        if len(tags) > 1:
            sb["models"][model]["arms"][arm] = {"_ambiguous": tags}
    return sb


def lookup(sb: dict, path: str):
    if path.startswith("@"):
        key = path[1:]
        if key not in sb or isinstance(sb[key], (dict, list)):
            raise RenderError(f"no top-level field {key!r}")
        return sb[key]
    parts = path.rsplit("/", 3)
    if len(parts) != 4:
        raise RenderError(f"{path!r}: want model/arm/class/metric")
    model, arm, cls, metric = parts
    models = sb.get("models", {})
    if model not in models:
        raise RenderError(f"{path!r}: no model {model!r} "
                          f"(have {sorted(models)})")
    arms = models[model]["arms"]
    if arm not in arms and "@" in arm:
        tag = arm.split("@", 1)[1]
        f = C.RESULTS / f"scoreboard_{tag}.json"
        if f.exists():  # a rot or smoke run, reachable only by tag
            extra = merge([f])["models"].get(model, {}).get("arms", {})
            arms = {**arms, **extra}
    if arm not in arms:
        raise RenderError(f"{path!r}: no arm {arm!r} (have "
                          f"{sorted(a for a in arms if '@' not in a)})")
    if "_ambiguous" in arms[arm]:
        raise RenderError(f"{path!r}: arm {arm!r} is in several reports "
                          f"({arms[arm]['_ambiguous']}); write "
                          f"{arm}@<tag>")
    node = arms[arm]["classes"]
    if cls not in node:
        raise RenderError(f"{path!r}: no class {cls!r} (have {sorted(node)})")
    cell = node[cls]
    if metric not in cell:
        raise RenderError(f"{path!r}: no metric {metric!r} "
                          f"(have {sorted(cell)})")
    return cell[metric]


def fmt(value, spec: str | None) -> str:
    if value is None:
        raise ValueError("value is null (not enough runs, or no such "
                         "questions)")
    if isinstance(value, (dict, list)):
        raise ValueError("value is not a scalar")
    if spec:
        return format(value, spec)
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def render(text: str, sb: dict) -> str:
    errors: list[str] = []

    def sub(m: re.Match) -> str:
        try:
            return fmt(lookup(sb, m.group(1).strip()), m.group(2))
        except (RenderError, ValueError) as e:
            errors.append(f"{m.group(0)}: {e}")
            return m.group(0)
    out = MARKER.sub(sub, text)
    if errors:
        raise RenderError("\n".join(errors))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("infile")
    ap.add_argument("outfile", nargs="?")
    ap.add_argument("--results", nargs="+", type=Path,
                    help="report files (default: every scoreboard_*.json; "
                    "AUX tags bind as arm@tag only)")
    args = ap.parse_args()
    files = args.results or sorted(C.RESULTS.glob("scoreboard_*.json"))
    if not files:
        print("no scoreboard_*.json in results/", file=sys.stderr)
        return 1
    sb = merge(files)
    try:
        out = render(Path(args.infile).read_text(), sb)
    except RenderError as e:
        print(f"render failed ({args.infile}):\n{e}", file=sys.stderr)
        return 1
    if args.outfile:
        Path(args.outfile).write_text(out)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
