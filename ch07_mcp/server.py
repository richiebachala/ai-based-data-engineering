"""ch07_mcp/server.py: the opspulse-data MCP server (ch07 level)."""
import os

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from ch07_mcp import data
from ch07_mcp.audit import audited, ensure_schema
from scoreboard import tools as T
from scoreboard.context import catalog_context

AGENT = os.environ.get("OPSPULSE_AGENT", "agent-scoreboard")
READ = ToolAnnotations(read_only_hint=True)
mcp = MCPServer("opspulse-data", instructions=data.INSTRUCTIONS)


@mcp.resource("opspulse://catalog")
def catalog() -> str:
    """Raw tables, descriptions, the four definitions and the tests."""
    return catalog_context()


@mcp.resource("opspulse://metrics")
def metrics() -> str:
    """Every governed metric with its description and dimensions."""
    return T.tool_list_metrics()


@mcp.prompt()
def data_access_policy() -> str:
    """The data-access policy the agent follows (Chapter 5)."""
    return data.POLICY


@mcp.tool(description=data.RUN_SQL_DOC, annotations=READ)
def run_sql(query: str) -> str:
    return audited(AGENT, "run_sql", {"query": query},
                   lambda: data.run_sql(query, user=AGENT))


@mcp.tool(description=data.QUERY_METRICS_DOC, annotations=READ)
def query_metrics(metrics: list[str], group_by: list[str] | None = None,
                  filters: dict[str, str] | None = None) -> str:
    args = {"metrics": metrics, "group_by": group_by, "filters": filters}
    return audited(AGENT, "query_metrics", args,
                   lambda: data.query_metrics(**args))


@mcp.tool(description=data.LIST_METRICS_DOC, annotations=READ)
def list_metrics() -> str:
    return audited(AGENT, "list_metrics", {}, data.list_metrics)


@mcp.tool(description=data.SEARCH_CATALOG_DOC, annotations=READ)
def search_catalog(query: str) -> str:
    return audited(AGENT, "search_catalog", {"query": query},
                   lambda: data.search_catalog(query))


@mcp.tool(description=data.GET_LINEAGE_DOC, annotations=READ)
def get_lineage(node: str, direction: str = "downstream",
                column: str | None = None) -> str:
    args = {"node": node, "direction": direction, "column": column}
    return audited(AGENT, "get_lineage", args,
                   lambda: data.get_lineage(**args))


@mcp.tool(description=data.LIST_DOCUMENTS_DOC, annotations=READ)
def list_documents() -> str:
    return audited(AGENT, "list_documents", {}, data.list_documents)


@mcp.tool(description=data.READ_DOCUMENT_DOC, annotations=READ)
def read_document(path: str) -> str:
    return audited(AGENT, "read_document", {"path": path},
                   lambda: data.read_document(path))


if __name__ == "__main__":
    ensure_schema()
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
