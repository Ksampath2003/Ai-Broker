"""DATABASE: gold-api.com, https://gold-api.com
A free feed of metal prices.

WHAT YOU GET    What gold, silver, platinum and palladium are worth right now, in US dollars per troy ounce. This is the
                price of the metal itself. A buyer pays a little less, and an auction bidder often pays more.
WHAT IT READS   https://api.gold-api.com/price/XAU, and the same for XAG, XPT and XPD
KEY OR SIGN-IN  None

RUN IT          python -m databases.gold_api
                python -m databases.gold_api silver
"""
from __future__ import annotations

from .common import About, eastern, get_json, program

ABOUT = About("gold-api.com", "https://gold-api.com", "The price of gold, silver, platinum and palladium right now",
              ask="a metal, or nothing for all four")
SYMBOLS = {"gold": "XAU", "silver": "XAG", "platinum": "XPT", "palladium": "XPD"}


def quote(metal: str) -> dict:
    return get_json(f"https://api.gold-api.com/price/{SYMBOLS[metal]}")


def prices(metals=("gold", "silver", "platinum")) -> dict[str, float]:
    return {metal: quote(metal).get("price") for metal in metals}


def read(args) -> list[dict]:
    asked = [word.lower() for word in args.words if word.lower() in SYMBOLS] or list(SYMBOLS)
    rows = []
    for metal in asked:
        now = quote(metal)
        rows.append({"title": metal.title(), "usd_per_troy_ounce": now.get("price"),
                     "price_from": eastern(now["updatedAt"]) if now.get("updatedAt") else None})
    return rows


if __name__ == "__main__":
    program(ABOUT, read)
