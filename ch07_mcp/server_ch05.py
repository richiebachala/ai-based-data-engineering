"""ch07_mcp/server_ch05.py: the ch05 tools over MCP, unchanged."""
from mcp.server import MCPServer

from scoreboard import tools as T

# ch05 names only; IMPLS also has explore_graph from Chapter 6.
CH05 = [
    "run_sql", "list_documents", "read_document", "search_catalog",
    "get_lineage", "list_metrics", "query_metrics",
]

mcp = MCPServer("opspulse-data-ch05")
for name in CH05:
    desc = T.BY_NAME[name]["function"]["description"]
    mcp.tool(name=name, description=desc)(T.IMPLS[name])

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
