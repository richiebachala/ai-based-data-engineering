"""ch11_self_healing/approve.py REF approve|deny REASON [--by NAME]
Record a decision on a change request, then wake its workflow."""
import argparse
import getpass

from dbos import DBOSClient

from ch11_self_healing import changes
from ch11_self_healing.workflow import PG

ap = argparse.ArgumentParser()
ap.add_argument("ref")
ap.add_argument("decision", choices=["approve", "deny"])
ap.add_argument("reason")
ap.add_argument("--by", default=getpass.getuser())
a = ap.parse_args()

req = changes.record_decision(a.ref, a.decision, a.reason, a.by)
print(f"{a.ref}: {req['status']} ({req['approvals']} of "
      f"{req['approvals_required']} approvals)")
if req["status"] in ("approved", "denied"):
    DBOSClient(system_database_url=PG).send(
        req["workflow_id"],
        {"decision": req["status"], "reason": a.reason},
        topic=a.ref)
