"""DATABASE: OpenFacet, https://openfacet.net
A benchmark of what online shops charge for diamonds. It is not used for bars and coins, so the buy list never asks it.

WHAT YOU GET    A shop price for one natural, GIA-graded diamond, from 0.01 to 6 carats. A used stone sells for far less.
WHAT IT READS   https://mcp.openfacet.net, an MCP server that OpenFacet runs
KEY OR SIGN-IN  None. Its terms allow ordinary internal use, but not republishing the data.

RUN IT          python -m databases.openfacet 1.01 H VS2
                The weight in carats, the color and the clarity
"""
from __future__ import annotations

import asyncio
from datetime import date

from mcp import Client

from .common import TIMEOUT, About, ApiError, program

ABOUT = About("OpenFacet", "https://openfacet.net", "Shop prices of natural diamonds. Not used for bars and coins",
              ask="carats, color and clarity, such as: 1.01 H VS2")


async def diamond_price(carat: float, color: str, clarity: str, shape: str = "round", stones: int = 1) -> dict:
    """Online retail benchmark for natural, GIA-graded diamonds."""
    # Their server breaks its own output schema for round stones, so strict checking of the reply is off.
    try:
        async with Client("https://mcp.openfacet.net/", validate_tool_results=False,
                          read_timeout_seconds=TIMEOUT) as client:
            reply = await client.call_tool("get_diamond_price", {
                "carat": carat, "color": color.upper(), "clarity": clarity.upper(), "shape": shape.lower()})
    except Exception as error:      # the client raises grouped errors when the site is down
        raise ApiError(f"could not reach OpenFacet: {type(error).__name__}") from error
    quote = reply.structured_content or {}
    if reply.is_error or not quote.get("total_usd"):
        raise ApiError("OpenFacet: " + (" ".join(getattr(c, "text", "") for c in reply.content) or "no price"))
    each = f"{quote['carat']} ct {quote['shape']} {quote['color']} {quote['clarity']}"
    return {"title": f"{stones} x {each}" if stones > 1 else each, "price_usd": float(quote["total_usd"] * stones),
            "kind": "retail", "url": quote["tracking_url"], "date": str(date.today()), "condition": "new"}


def read(args) -> list[dict]:
    if len(args.words) != 3:
        raise ApiError("Give the carats, color and clarity, such as: 1.01 H VS2")
    return [asyncio.run(diamond_price(float(args.words[0]), args.words[1], args.words[2]))]


if __name__ == "__main__":
    program(ABOUT, read)
