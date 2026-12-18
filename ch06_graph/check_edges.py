"""Unsupported claimed edges vs walked edges and graph.edges."""
from __future__ import annotations

import re

from scoreboard.context import pg

CLAIM = re.compile(
    r"([a-z][a-z0-9_.]+)\s+-([A-Z_]+)->\s+([a-z][a-z0-9_.]+)",
    re.I)


def unsupported_edges(answer: str, walked: list[str]) -> list[str]:
    """Edges written in the answer that the tool did not walk and the
    graph does not hold."""
    held = set(walked)
    with pg() as conn:
        for src, rel, dst in conn.execute(
                "SELECT src, relation, dst FROM graph.edges "
                "WHERE source <> 'llm'"):
            held.add(f"{src} -{rel}-> {dst}")
            held.add(f"{_label(src)} -{rel}-> {_label(dst)}")
    bad = []
    for m in CLAIM.finditer(answer):
        claim = f"{m.group(1)} -{m.group(2).upper()}-> {m.group(3)}"
        if claim not in held and _swap(claim) not in held:
            bad.append(claim)
    return bad


def _label(nid: str) -> str:
    kind, _, rest = nid.partition(".")
    return f"{kind}.{rest.split('.')[-1]}" if rest else nid


def _swap(claim: str) -> str:
    left, rel, right = claim.split(" ", 2)
    rel = rel.strip("-")
    right = right.lstrip("> ").strip()
    return f"{left} -{rel}-> {right}"
