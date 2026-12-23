"""What a level may see of the platform.

A chapter that adds platform objects tags them in dbt with
``meta: {level: chNN}`` (on a source, a model or one column). Every arm
hides them unless its level lists the tag under ``show:``, so a rerun of
an earlier level sees the platform it saw when it was first run.
``agent.run_episode`` sets SHOW per episode; the default hides.
"""

from __future__ import annotations

SHOW: frozenset[str] = frozenset()


def _level(node: dict) -> str | None:
    meta = node.get("meta") or (node.get("config") or {}).get("meta") or {}
    return meta.get("level")


def tagged(m: dict) -> dict[str, str]:
    """{unique_id or unique_id.column: level} for every tagged object."""
    out = {}
    for uid, n in list(m["sources"].items()) + list(m["nodes"].items()):
        if _level(n):
            out[uid] = _level(n)
        for col, c in (n.get("columns") or {}).items():
            if _level(c):
                out[f"{uid}.{col}"] = _level(c)
    return out


def hidden(m: dict, show: frozenset[str] | None = None) -> set[str]:
    """Tagged objects the level does not show, and every test on one."""
    show = SHOW if show is None else show
    out = {u for u, lv in tagged(m).items() if lv not in show}
    for uid, n in m["nodes"].items():
        deps = set((n.get("depends_on") or {}).get("nodes") or [])
        if n.get("resource_type") == "test" and deps & out:
            out.add(uid)
    return out


def filtered(m: dict, show: frozenset[str] | None = None) -> dict:
    """The manifest without the hidden nodes (columns stay: lineage is
    node-level)."""
    gone = {u for u in hidden(m, show) if u.count(".") <= 3
            and (u in m["nodes"] or u in m["sources"])}
    if not gone:
        return m
    out = dict(m)
    for key in ("nodes", "sources"):
        out[key] = {u: n for u, n in m[key].items() if u not in gone}
    for key in ("child_map", "parent_map"):
        out[key] = {u: [x for x in xs if x not in gone]
                    for u, xs in m[key].items() if u not in gone}
    return out
