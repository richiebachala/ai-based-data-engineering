"""ch10_ingestion/extract.py: two readers that must agree."""
from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent, NativeOutput

from ch10_ingestion.contract import Contract
from ch10_ingestion.summary import model

LABELS = {"Contract ID": "contract_id", "Customer ID": "customer_id",
          "Service tier": "service_tier",
          "Response SLA (hours)": "sla_response_hours",
          "Uptime commitment": "uptime_pct",
          "Renewal date": "renewal_date",
          "Annual fee (USD)": "annual_fee_usd",
          "Auto-renew": "auto_renew",
          "Notice period (days)": "notice_days"}


class Clauses(BaseModel):
    sla_response_hours: int | None
    uptime_pct: float | None = Field(
        description="a percentage as written: 99.5 for 99.5%")
    renewal_date: str | None
    notice_days: int | None


reader2 = Agent(model, output_type=NativeOutput(Clauses),
                system_prompt="Read the contract text. Return a field as "
                "null if the text does not state it. Do not infer.")


def read_terms(tables: list[dict]) -> dict:
    """Reader one: the commercial-terms table, label to field."""
    rows = {r["Field"]: r["Value"] for r in tables[0]["rows"]}
    t = {field: rows[label] for label, field in LABELS.items()}
    t["uptime_pct"] = t["uptime_pct"].rstrip("%")
    t["annual_fee_usd"] = t["annual_fee_usd"].replace(",", "")
    t["auto_renew"] = t["auto_renew"] == "Yes"
    return Contract(**t).model_dump(mode="json")  # types and ranges


def decide(parsed: dict) -> tuple[str, dict]:
    try:
        t = read_terms(parsed["tables"])
    except (KeyError, IndexError, ValidationError) as e:
        return "quarantine", {"invalid": str(e)[:300]}
    c = reader2.run_sync(parsed["clauses"]).output.model_dump()
    state = {k: "not_found" if c[k] is None
             else "agree" if str(c[k]) == str(t[k]) else "conflicting"
             for k in c}
    clash = {k: (t[k], c[k]) for k in c if state[k] == "conflicting"}
    if clash:
        return "quarantine", {"disagree": clash, "state": state}
    return "accept", {"row": t, "state": state}
