"""What a real buyer would pay today: the highest live bids on Pure (collectpure.com), a US marketplace.

House rules, checked against the site on 2026-12-26: robots.txt allows product pages and closes only the cart, checkout
and dashboard. The terms do not mention automated reading. One page a second, only for products a lot matches.

A bid here becomes a promise only when you accept it with the item in hand. Nothing in this file can accept one.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

import httpx

PRODUCT = "https://www.collectpure.com/marketplace/product/"
# Pure's seller fee at the starting tier, read from its fee schedule on 2026-12-26. It comes off the payout.
FEES = {"gold": 0.0075, "silver": 0.01, "platinum": 0.01, "palladium": 0.01, "collectible": 0.015}


class PriceError(Exception):
    pass


def page_data(page: str) -> str:
    """The data the page was drawn from. It arrives in pieces, each one a JSON string."""
    return "".join(piece[1] for raw in re.findall(r"self\.__next_f\.push\((\[.*?\])\)</script>", page, re.S)
                   if len(piece := json.loads(raw)) > 1 and isinstance(piece[1], str))


def parse_product(page: str) -> dict:
    """The highest bid for each condition, as {"title", "bids": {condition: {"price", "wanted"}}}. Prices are dollars."""
    title = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    shown = re.search(r"Highest Bid.{0,400}?\$\s*(?:<!-- -->)?([\d,]+\.\d\d)", page, re.S)
    data, offers = page_data(page), []
    for start in re.finditer(r'"orderbook_offer_live":', data):
        offers += json.JSONDecoder().raw_decode(data[start.end():])[0] or []
    if not title or not shown or not offers:
        raise PriceError("No live bid is shown.")
    names = dict(re.findall(r'"id":"([0-9a-f-]{36})","title":"([^"]+)"', data))
    # A page also carries a few related products. The one on show is the one whose bid matches the price in view.
    price = round(float(shown[1].replace(",", "")) * 100)
    main = next((o["product_id"] for o in offers if o["price"] == price), None)
    if not main:
        raise PriceError("The bid in view does not match the page's own data.")
    bids: dict[str, dict] = {}
    for offer in offers:
        if offer["product_id"] != main or not offer.get("active"):
            continue
        name = names.get(offer.get("variant_id") or "", "")
        if offer["price"] / 100 > bids.get(name, {"price": 0})["price"]:
            bids[name] = {"price": offer["price"] / 100, "wanted": offer.get("quantity")}
    return {"title": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title[1])).strip(), "bids": bids}


def read(slugs: list[str], user_agent: str, pause: float = 1.0) -> dict[str, dict]:
    """One entry per product. A product with no bid keeps the reason in `error`."""
    out = {}
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": user_agent}) as http:
        for slug in slugs:
            time.sleep(pause)
            row = {"url": PRODUCT + slug, "read_at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
            reply = http.get(PRODUCT + slug)
            if reply.status_code in (403, 429):
                raise PriceError(f"Pure refused the page ({reply.status_code}). Stop and try again later.")
            try:
                if reply.status_code != 200:
                    raise PriceError(f"Pure has no page for this product ({reply.status_code}).")
                row |= parse_product(reply.text)
            except PriceError as error:
                row["error"] = str(error)
            out[slug] = row
    return out
