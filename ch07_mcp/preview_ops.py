"""ch07_mcp/preview_ops.py: a change request that asks a person first.
A preview of Chapter 11. Files a request; deletes nothing."""
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver import (AcceptedElicitation, Elicit,
                                  ElicitationResult, Resolve)
from pydantic import BaseModel

from ch07_mcp.audit import file_request
from ch07_mcp.data import count_tickets

mcp = MCPServer("opspulse-ops-preview")


class Confirm(BaseModel):
    ok: bool


async def ask(customer_id: int) -> Elicit[Confirm]:
    n = count_tickets(customer_id)
    return Elicit(f"File a request to delete {n} support tickets for "
                  f"customer {customer_id}? A data owner must still "
                  "approve it.", Confirm)


@mcp.tool()
def request_ticket_deletion(
    customer_id: int,
    confirm: Annotated[ElicitationResult[Confirm], Resolve(ask)],
) -> str:
    """File a request to delete a customer's support tickets, after
    the person confirms. Deletes nothing."""
    match confirm:
        case AcceptedElicitation(data=Confirm(ok=True)):
            ref = file_request("delete_tickets",
                               {"customer_id": customer_id})
            return f"Request {ref} filed; nothing is deleted yet."
        case _:
            return "Not filed: the person did not confirm."


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8766)
