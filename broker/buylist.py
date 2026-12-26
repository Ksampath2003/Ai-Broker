"""The buying simulation: which open lots a real buyer would take off your hands at a profit, and the most to bid.

Plain code, no AI. It places no bid, contacts no buyer and spends nothing. Run `python -m broker buylist`.

The page works the limits out again in the browser when you move the profit target, with the same formula as `limit`.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import buyers, config
from .match import Match, Skip, identify
from .models import Lot

TEMPLATE = Path(__file__).with_name("buylist.html")
DATA, PAGE = config.DATA / "buylist.json", config.DATA / "buylist.html"
SITES = {"usauctionbrokers": "usauctionbrokers.com", "kbid": "K-BID"}


def limit(net: float, shipping: float, premium_pct: float, tax_rate: float, target: float) -> float:
    """The highest bid that still leaves `target` profit on everything spent. Rounded down to a cent."""
    bid = (net / (1 + target) - shipping) / ((1 + premium_pct / 100) * (1 + tax_rate))
    return max(0.0, math.floor(bid * 100) / 100)


def cost(bid: float, shipping: float, premium_pct: float, tax_rate: float) -> float:
    return bid * (1 + premium_pct / 100) * (1 + tax_rate) + shipping


def shipping_guess(net: float, cfg: dict) -> float:
    """Neither site shows shipping before the sale, so this is a guess for an insured parcel holding this lot alone."""
    return round(cfg["costs"]["parcel"] + net * cfg["costs"]["insurance_rate"], 2)


def offer(match: Match, bids: dict[str, dict]) -> tuple[str, dict]:
    """The condition to price at, and its bid. A graded coin takes the best bid at or below its grade. Any other
    item takes the lowest bid on the page, because the listing's own word on condition proves nothing."""
    if match.condition:
        grade = int(match.condition[2:])
        below = {name: bid for name, bid in bids.items()
                 if (found := re.match(r"(?:MS|PR|PF|AU|XF|EF|VF)(\d\d)", name)) and int(found[1]) <= grade}
        if not below:
            raise buyers.PriceError(f"The buyer has no bid for {match.condition} today.")
        return max(below.items(), key=lambda item: item[1]["price"])
    if not bids:
        raise buyers.PriceError("The buyer has no bid for this today.")
    return min(bids.items(), key=lambda item: item[1]["price"])


def price(lot: Lot, match: Match, product: dict, spot: dict[str, float], cfg: dict) -> dict:
    """One line of the list: everything the page needs to work out a limit and explain it."""
    if product.get("error"):
        raise buyers.PriceError(product["error"])
    condition, bid = offer(match, product["bids"])
    fee = buyers.FEES["collectible" if match.collectible else match.metal]
    net = round(match.units * bid["price"] * (1 - fee), 2)
    notes = list(match.confirm)
    if bid["wanted"] is not None and bid["wanted"] < match.units:
        notes.append(f"The buyer's best price is only for {bid['wanted']} today, and this lot is {match.units:g}.")
    premium = cfg["costs"]["default_premium_pct"] if lot.premium_pct is None else lot.premium_pct
    if lot.premium_pct is None:
        notes.append(f"The auction's premium could not be read, so {premium:g}% is assumed.")
    return {"id": lot.lot_id, "site": SITES.get(lot.source, lot.source), "url": lot.url, "title": lot.title,
            "what": match.what, "metal": match.metal, "ends": lot.end_time, "next": lot.next_bid,
            "opens": lot.starting_bid, "premium": premium, "shipping": shipping_guess(net, cfg),
            "units": match.units, "bid": bid["price"], "condition": condition, "fee": fee, "net": net,
            "product": product["title"], "product_url": product["url"],
            "metal_value": round(match.ounces * match.units * spot[match.metal], 2) if match.metal in spot else None,
            "notes": notes}


def build(lots: list[Lot], products: dict[str, dict], spot: dict[str, float], cfg: dict) -> dict:
    rows, skipped = [], Counter()
    for lot in lots:
        if lot.ships is False:
            skipped["Pickup only"] += 1
            continue
        match = identify(lot)
        if isinstance(match, Skip):
            skipped["Not clear enough to price, or no buyer for it"] += 1
            continue
        try:
            rows.append(price(lot, match, products[match.slug], spot, cfg))
        except buyers.PriceError:
            skipped["The buyer has no bid for it today"] += 1
    return {"read_at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "target": cfg["target"]["min_roi"],
            "tax": cfg["costs"]["purchase_tax_rate"], "spot": spot, "looked_at": len(lots),
            "sites": dict(Counter(SITES.get(lot.source, lot.source) for lot in lots)),
            "skipped": dict(skipped), "rows": rows}


def wanted(lots: list[Lot]) -> list[str]:
    """The buyer's product pages worth opening for these lots."""
    found = (identify(lot) for lot in lots if lot.ships is not False)
    return sorted({match.slug for match in found if isinstance(match, Match)})


def write(result: dict) -> Path:
    config.DATA.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(result, indent=1))
    # "<" is escaped so nothing in a listing can close the script tag the data sits in.
    PAGE.write_text(TEMPLATE.read_text().replace("/*DATA*/null", json.dumps(result).replace("<", "\\u003c")))
    return PAGE
