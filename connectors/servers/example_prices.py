"""Copy this file to start a new price server. The data here is made up."""
from mcp.server import MCPServer

server = MCPServer("example_prices")


@server.tool()
def search_sold(query: str, limit: int = 10) -> list[dict]:
    """Search completed sales. Returns the newest first."""
    # Replace this with a call to your data provider.
    rows = [
        {"title": f"EXAMPLE {query} A", "price_usd": 41.0, "kind": "sold",
         "url": "https://example.com/sale/1", "date": "2026-12-01", "condition": "used"},
        {"title": f"EXAMPLE {query} B", "price_usd": 48.5, "kind": "sold",
         "url": "https://example.com/sale/2", "date": "2026-11-20", "condition": "used"},
    ]
    return rows[:limit]


if __name__ == "__main__":
    server.run()
