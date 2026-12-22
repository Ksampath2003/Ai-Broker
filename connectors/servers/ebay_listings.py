"""MCP server for eBay listings that are still for sale (Browse API). It has no sold prices.

Read the eBay note in connectors/README.md before turning this on.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from broker import free_apis  # noqa: E402

server = MCPServer("ebay_listings")


@server.tool()
def search_listings(query: str, limit: int = 10) -> list[dict]:
    """Fixed-price eBay US listings that have NOT sold. Every price is an asking price."""
    try:
        return free_apis.ebay_listings(query, limit)
    except free_apis.ApiError as error:
        raise ToolError(str(error)) from error


if __name__ == "__main__":
    server.run()
