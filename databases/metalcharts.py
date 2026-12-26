"""DATABASE: MetalCharts, https://metalcharts.org
A feed of metal prices, used as the main one once its key is added. gold-api.com then only checks it.

WHAT YOU GET    What gold, silver and platinum are worth right now, in US dollars per troy ounce
WHAT IT READS   https://api.metalcharts.org/v1/prices
KEY OR SIGN-IN  METALCHARTS_API_KEY in .env. The free plan allows 200 calls a month, and each run uses one.

RUN IT          python -m databases.metalcharts

NOT TRIED YET   Written from its documentation and tested with made-up replies, because there is no key yet.
"""
from __future__ import annotations

from .common import About, ApiError, get_json, key, program

ABOUT = About("MetalCharts", "https://metalcharts.org", "The price of gold, silver and platinum right now",
              ask="nothing: it always gives all three", keys=("METALCHARTS_API_KEY",))
SYMBOLS = {"gold": "XAU", "silver": "XAG", "platinum": "XPT"}


def prices() -> dict[str, float]:
    data = get_json("https://api.metalcharts.org/v1/prices",
                    headers={"Authorization": f"Bearer {key('METALCHARTS_API_KEY')}"}).get("data", {})
    found = {}
    for metal, symbol in SYMBOLS.items():
        quote = data.get(symbol) or {}
        if quote.get("stale") or quote.get("currency", "USD") != "USD" or quote.get("unit", "toz") != "toz":
            raise ApiError(f"MetalCharts gave an old {metal} price or one in an unexpected unit")
        found[metal] = quote.get("price")
    return found


def read(args) -> list[dict]:
    return [{"title": metal.title(), "usd_per_troy_ounce": price} for metal, price in prices().items()]


if __name__ == "__main__":
    program(ABOUT, read)
