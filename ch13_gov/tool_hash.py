"""ch13_gov/tool_hash.py: re-approve when a tool description changes."""
import hashlib

APPROVED = {
    "run_sql": hashlib.sha256(
        b"Run a read-only SQL query against Trino."
    ).hexdigest()[:16],
}


def check(name: str, description: str) -> None:
    expected = APPROVED.get(name)
    if expected is None:
        raise PermissionError(f"{name}: not on the allowlist")
    got = hashlib.sha256(description.encode()).hexdigest()[:16]
    if got != expected:
        raise PermissionError(
            f"{name}: description changed ({got}); re-approve")
