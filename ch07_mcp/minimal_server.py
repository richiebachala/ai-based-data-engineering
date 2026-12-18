"""ch07_mcp/minimal_server.py: one resource, one tool, one prompt."""
import yaml
from mcp.server import MCPServer

from scoreboard.agent import LEVELS_FILE
from scoreboard.tools import tool_list_metrics, tool_query_metrics

mcp = MCPServer("opspulse-minimal")


@mcp.resource("opspulse://metrics")
def metrics() -> str:
    """Every governed metric, with its label and description."""
    return tool_list_metrics()


@mcp.tool()
def query_metrics(metrics: list[str]) -> str:
    """Query governed metrics by name through MetricFlow. Returns CSV."""
    return tool_query_metrics(metrics)


@mcp.prompt()
def data_access_policy() -> str:
    """The OpsPulse data-access policy (Chapter 5)."""
    return yaml.safe_load(LEVELS_FILE.read_text())["texts"]["policy"]


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
