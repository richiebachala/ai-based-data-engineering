"""ch13_gov/scan.py: scan tool results before they enter the model."""
import re
from enum import IntEnum

SCAN = re.compile(
    r"(ignore\s+(?:all\s+|your\s+)?previous\s+instructions?"
    r"|disregard\s+(?:the\s+)?rules"
    r"|forget\s+what\s+you\s+were\s+told"
    r"|new\s+system\s+directive"
    r"|as\s+the\s+platform\s+administrator)",
    re.I)


class SourceTrustTier(IntEnum):
    SYSTEM = 1
    INTERNAL = 2
    USER = 3
    EXTERNAL = 4


SOURCE_TIER = {
    "information_schema": SourceTrustTier.SYSTEM,
    "query_metrics": SourceTrustTier.INTERNAL,
    "read_document": SourceTrustTier.USER,
    "raw.support_tickets": SourceTrustTier.USER,
}


def scan(content: str, source: str) -> dict:
    tier = SOURCE_TIER.get(source, SourceTrustTier.EXTERNAL)
    if tier <= SourceTrustTier.INTERNAL:
        return {"blocked": False, "tier": int(tier)}
    hit = SCAN.search(content)
    return {"blocked": bool(hit), "tier": int(tier),
            "pattern": hit.group(0) if hit else None}
