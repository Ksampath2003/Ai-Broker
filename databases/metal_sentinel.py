"""DATABASE: Metal Sentinel, https://metal-sentinel.com, reached through RapidAPI
A feed of metal prices, used only when MetalCharts fails.

WHAT YOU GET    What gold, silver and platinum are worth right now, in US dollars per troy ounce
WHAT IT READS   https://metal-sentinel.p.rapidapi.com/api/metal-quote, once per metal
KEY OR SIGN-IN  RAPIDAPI_KEY in .env. The free plan allows 7,500 calls a month, and each run uses three.

RUN IT          python -m databases.metal_sentinel

NOT TRIED YET   Written from its documentation and tested with made-up replies, because there is no key yet.
"""
from __future__ import annotations

from .common import About, ApiError, get_json, key, program

ABOUT = About("Metal Sentinel", "https://metal-sentinel.com", "The price of gold, silver and platinum right now",
              ask="nothing: it always gives all three", keys=("RAPIDAPI_KEY",))
HOST = "metal-sentinel.p.rapidapi.com"
SYMBOLS = {"gold": "AU", "silver": "AG", "platinum": "PT"}


def prices() -> dict[str, float]:
    headers = {"X-RapidAPI-Key": key("RAPIDAPI_KEY"), "X-RapidAPI-Host": HOST}
    found = {}
    for metal, symbol in SYMBOLS.items():
        reply = get_json(f"https://{HOST}/api/metal-quote", headers=headers, params={"symbol": symbol, "currency": "USD"})
        quote = (reply.get("results") or [{}])[0]     # errors arrive as HTTP 200 without results
        if quote.get("unit") != "OUNCE":
            raise ApiError(f"Metal Sentinel gave no {metal} price per ounce")
        found[metal] = quote.get("mid")
    return found


def read(args) -> list[dict]:
    return [{"title": metal.title(), "usd_per_troy_ounce": price} for metal, price in prices().items()]


if __name__ == "__main__":
    program(ABOUT, read)
