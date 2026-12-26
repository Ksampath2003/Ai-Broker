"""The buying simulation: which open lots a real buyer would take off your hands at a profit, and the most to bid.

Plain code, no AI. It places no bid, contacts no buyer and spends nothing. Run `python -m broker buylist`.

The page works the limits out again in the browser when you move the profit target, with the same formula as `limit`.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from databases import gold_api
from databases import pure as buyers
from databases.bullock import Bullock
from databases.common import ApiError
from databases.kbid import KBid

from . import config, live_bids, past
from .free_apis import metal_spot
from .match import Match, Skip, identify
from .models import Lot

TEMPLATE = Path(__file__).with_name("buylist.html")
DATA, PAGE = config.DATA / "buylist.json", config.DATA / "buylist.html"
SITES = {"usauctionbrokers": "usauctionbrokers.com", "kbid": "K-BID", "bullock": "Matthew Bullock"}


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
        return max(below.items(), key=lambda item: (item[1]["price"], item[0]))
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
    if match.collectible and not match.condition and not any(re.match(r"LP|Cull|Pure", name) for name in product["bids"]):
        notes.append(f"The buyer's lowest bid is for {condition}. If the coin was cleaned or damaged, expect less.")
    if bid["wanted"] is not None and bid["wanted"] < match.units:
        notes.append(f"The buyer's best price is only for {bid['wanted']} today, and this lot is {match.units:g}.")
    premium = cfg["costs"]["default_premium_pct"] if lot.premium_pct is None else lot.premium_pct
    if lot.premium_pct is None:
        notes.append(f"The auction's premium could not be read, so {premium:g}% is assumed.")
    return {"id": lot.lot_id, "site": SITES.get(lot.source, lot.source), "url": lot.url, "title": lot.title,
            "what": match.what, "metal": match.metal, "ends": lot.end_time, "next": lot.next_bid, "current": None,
            "opens": lot.starting_bid, "premium": premium,
            "shipping": shipping_guess(net, cfg) if lot.shipping is None else lot.shipping,
            "shipping_known": lot.shipping is not None, "kind": match.kind,
            "shipping_note": "free if paid within 5 days" if lot.source == "bullock" and lot.shipping == 0 else "",
            "units": match.units, "bid": bid["price"], "condition": condition, "fee": fee, "net": net,
            "product": product["title"], "product_url": product["url"],
            "metal_value": round(match.ounces * match.units * spot[match.metal], 2) if match.metal in spot else None,
            "notes": notes}


def net_today(products: dict[str, dict]):
    """What the buyer would pay today for a match, after its fee. None when it has no bid."""
    def net(match: Match) -> float | None:
        product = products.get(match.slug) or {}
        try:
            _, bid = offer(match, product.get("bids") or {})
        except buyers.PriceError:
            return None
        return match.units * bid["price"] * (1 - buyers.FEES["collectible" if match.collectible else match.metal])
    return net


def evidence(sales: list[dict], cfg: dict) -> dict:
    """Finished lots, kind by kind, as [paid before shipping as a share of what the buyer paid, that amount, shipping]."""
    by_kind: dict[str, list] = {}
    for sale in sales:
        ship = shipping_guess(sale["value"], cfg) if sale["shipping"] is None else sale["shipping"]
        by_kind.setdefault(sale["kind"], []).append([sale["share"], sale["value"], ship])
    days = sorted(sale["day"] for sale in sales)
    return {"past": by_kind, "past_metal": {sale["kind"]: sale["metal"] for sale in sales}, "past_days": [days[0], days[-1]] if days else [],
            "past_sites": dict(Counter(SITES.get(sale["site"], sale["site"]) for sale in sales))}


def build(lots: list[Lot], products: dict[str, dict], spot: dict[str, float], cfg: dict,
          sales: list[dict] = ()) -> dict:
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
            "tax": cfg["costs"]["purchase_tax_rate"], "tax_note": cfg["costs"].get("tax_note", ""), "spot": spot, "looked_at": len(lots),
            "sites": dict(Counter(SITES.get(lot.source, lot.source) for lot in lots)),
            "skipped": dict(skipped), "rows": rows} | evidence(sales, cfg)


def wanted(lots: list[Lot]) -> list[str]:
    """The buyer's product pages worth opening for these lots."""
    found = (identify(lot) for lot in lots if lot.ships is not False)
    return sorted({match.slug for match in found if isinstance(match, Match)})


def add_hidden_bids(result: dict) -> str:
    """Fills in current bids and shipping for the most valuable usauctionbrokers.com lots, through your own sign-in."""
    rows = {row["id"]: row for row in result["rows"] if row["site"] == SITES["usauctionbrokers"]}
    best = sorted(rows, key=lambda lot_id: -rows[lot_id]["net"])[:live_bids.MAX_LOTS]
    try:
        seen = live_bids.current_bids(best)
    except live_bids.BidError as error:
        return str(error)
    for bid in seen:
        rows[bid["lot_id"]]["current"] = bid["current_bid"]
        if bid["shipping"] is not None:
            rows[bid["lot_id"]] |= {"shipping": bid["shipping"], "shipping_known": True}
    read = sum(bid["current_bid"] is not None for bid in seen)
    return f"Read the current bid on {read} of {len(rows)} usauctionbrokers.com lots, the most valuable first."


def metal_prices() -> dict[str, float]:
    """Only used to show how the buyer's price compares with the metal in the item. No limit depends on it."""
    spot = metal_spot()["usd_per_troy_ounce"]
    try:
        spot["palladium"] = float(gold_api.prices(["palladium"])["palladium"])
    except (ApiError, KeyError, TypeError, ValueError):
        pass
    return spot


def read_kbid(cfg: dict, known: set[str]) -> tuple[list[Lot], list[Lot]]:
    site = KBid(cfg)
    lots, sold = site.fetch(), site.fetch_sold(known)
    site.add_premiums([lot for lot in lots + sold if lot.ships and isinstance(identify(lot), Match)])
    return lots, sold


def read_bullock(cfg: dict, known: set[str]) -> tuple[list[Lot], list[Lot]]:
    site = Bullock(cfg)
    return site.fetch(), site.fetch_sold(known)


def run(lots: list[Lot], cfg: dict) -> None:
    """`lots` are the saved usauctionbrokers.com lots. The other sites and the buyer's prices are read fresh."""
    saved = past.remember([])
    known = {re.search(r"/auctions?/(\d+)", lot.url)[1] for lot in saved}
    with ThreadPoolExecutor() as pool:      # one reader per site, so no site sees two requests at once
        (kbid, kbid_sold), (bullock, bullock_sold) = pool.map(lambda read: read(cfg, known), (read_kbid, read_bullock))
    sold = past.remember(kbid_sold + bullock_sold)
    now = datetime.now(timezone.utc).isoformat()
    lots = [lot for lot in lots if lot.category.startswith("Coins") and lot.end_time > now] + kbid + bullock
    spot = metal_prices()
    products = buyers.read_products(wanted(lots + sold), cfg["source"]["user_agent"])
    result = build(lots, products, spot, cfg, past.sales(sold, net_today(products), past.remember_prices(spot), spot))
    print(add_hidden_bids(result))
    page = write(result)
    good = [row for row in result["rows"]
            if limit(row["net"], row["shipping"], row["premium"], result["tax"], result["target"]) >= (row["next"] or row["current"] or row["opens"] or 0.01)]
    print(f"Looked at {len(lots)} lots. {len(result['rows'])} have a buyer, and {len(good)} are still under the limit for "
          f"{result['target']:.1%}. Compared with {sum(result['past_sites'].values())} past sales. Open {page}")


def write(result: dict) -> Path:
    config.DATA.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(result, indent=1))
    # "<" is escaped so nothing in a listing can close the script tag the data sits in.
    PAGE.write_text(TEMPLATE.read_text().replace("/*DATA*/null", json.dumps(result).replace("<", "\\u003c")))
    return PAGE
