"""Score extracted edges against the graph (Listing 6-13), and find edges
an answer claims that neither the walk nor graph.edges holds."""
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


def score_extraction(llm: set[tuple], true: set[tuple],
                     named: dict[str, set[str]]) -> dict:
    """llm: (doc, node) mentions; true: undirected (a, b) node pairs;
    named: doc -> the platform nodes its text names (string match)."""
    def joined(a, b):
        return (a, b) in true or (b, a) in true

    pairs = {(a, b) for d, a in llm for e, b in llm
             if d == e and a < b}
    precision = (sum(joined(a, b) for a, b in pairs) / len(pairs)
                 if pairs else 0.0)
    expected = {(a, b) for ns in named.values() for a in ns for b in ns
                if a < b and joined(a, b)}
    recall = (len(expected & pairs) / len(expected)
              if expected else 0.0)
    return {"precision": round(precision, 3), "recall": round(recall, 3),
            "pairs": len(pairs), "expected": len(expected)}


def _label(nid: str) -> str:
    kind, _, rest = nid.partition(".")
    return f"{kind}.{rest.split('.')[-1]}" if rest else nid


def _swap(claim: str) -> str:
    left, rel, right = claim.split(" ", 2)
    rel = rel.strip("-")
    right = right.lstrip("> ").strip()
    return f"{left} -{rel}-> {right}"
