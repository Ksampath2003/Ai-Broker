"""MCP server for current bids on usauctionbrokers.com, read through your own signed-in account.

The reading itself is in broker/live_bids.py. It can only look at a page; it has no way to bid.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from broker import live_bids  # noqa: E402

server = MCPServer("live_bids")


@server.tool()
def current_bids(lot_ids: list[str]) -> list[dict]:
    """Current bid and shipping cost in US dollars for up to 20 open lots, with the time each was read.

    A lot that could not be read has its reason in error. Do not ask again right away if the site is limiting reads.
    """
    try:
        return live_bids.current_bids(lot_ids)
    except live_bids.BidError as error:
        raise ToolError(str(error)) from error


if __name__ == "__main__":
    server.run()
