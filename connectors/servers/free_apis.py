"""MCP server for the free price APIs: PCGS coins, OpenFacet diamonds, and metal spot prices.

The calls themselves are in databases/. This file decides what an agent sees.
"""
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from broker.free_apis import metal_spot as combined_spot  # noqa: E402
from databases import openfacet, pcgs  # noqa: E402
from databases.common import ApiError  # noqa: E402

server = MCPServer("free_apis")


@server.tool()
def coin_prices(pcgs_no: str, grade: int, plus_grade: bool = False) -> list[dict]:
    """Past auction sales and the PCGS guide price for one US or world coin.

    pcgs_no is the PCGS catalog number for that exact date, mint mark and variety (for example 7953 for a 1929 $2.50
    Indian). Find it with a web search first; never guess it, and check that the returned title is the same coin.
    grade is the number on the 1-70 scale, such as 63 for MS63.
    All prices are for professionally graded coins. For a coin that no grading company has graded, a match is "loose":
    a seller's own "Gem BU" is not a grade.
    """
    try:
        return pcgs.coin_prices(pcgs_no, grade, plus_grade)
    except ApiError as error:
        raise ToolError(str(error)) from error


@server.tool()
async def diamond_price(carat: float, color: str, clarity: str,
                        origin: Literal["natural", "lab", "unstated"],
                        shape: Literal["round", "cushion", "radiant", "emerald", "oval", "pear", "marquise", "heart"] = "round",
                        stones: int = 1) -> list[dict]:
    """Online retail benchmark for a natural, GIA-graded diamond from 0.01 to 6 carats, color D-M, clarity FL-SI2.

    carat is the weight of ONE stone, never a total weight. For matching stones, give the count in stones; if the
    listing does not state the count, do not use this tool. For a range such as G-H or VS2-SI1, use the lower grade.
    origin is what the listing says about the diamond: "unstated" if it says nothing. Lab-grown stones are refused.
    The price covers the diamonds only, not the setting. Report it with kind "retail".
    """
    if origin == "lab":
        raise ToolError("Lab-grown diamonds sell for a small fraction of natural ones. This benchmark does not apply.")
    try:
        row = await openfacet.diamond_price(carat, color, clarity, shape, stones)
    except ApiError as error:
        raise ToolError(str(error)) from error
    row["title"] += ", benchmark for NATURAL GIA-graded stones (OpenFacet)"
    if origin == "unstated":
        row["title"] += "; this listing does not say natural"
    return [row]


@server.tool()
def metal_spot() -> dict:
    """Gold, silver and platinum in US dollars per troy ounce, with the feeds used."""
    try:
        return combined_spot()
    except ApiError as error:
        raise ToolError(str(error)) from error


if __name__ == "__main__":
    server.run()
