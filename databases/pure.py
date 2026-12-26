"""DATABASE: Pure, https://www.collectpure.com
A US marketplace where people post what they will pay for bars and coins. This is the buyer the buy list sells to.

WHAT YOU GET    The highest price someone is bidding right now for a product, for each condition, and how many they want.
                A bid becomes a promise only when you accept it with the item in hand. Nothing here can accept one.
WHAT IT READS   The site map, to find the product
                Each matching product's page
KEY OR SIGN-IN  None

RUN IT          python -m databases.pure silver eagle
                python -m databases.pure                      (a few common gold, silver, platinum and palladium products)

HOUSE RULES     Checked against the site on 2026-12-26: robots.txt allows product pages and closes only the cart, checkout
                and dashboard. The terms do not mention automated reading. One page a second, only for products asked for.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

import httpx

from broker import config

from .common import About, ApiError, program

ABOUT = About("Pure", "https://www.collectpure.com", "What a real US buyer is bidding today for a bar or coin")
COMMON = ("american-gold-eagle-1oz-bu-varied-year000207", "1-oz-gold-bar-accredited-brands-uncarded-9999-fine000177",
          "american-silver-eagle-1-oz-varied-year000225", "10-oz-silver-bar-999-fine-elemetalopmjm-bullionsd-bullion005",
          "90-mixed-denominations-halves-quarters-dimes000228", "1-oz-american-Platinum-eagle-9995-fine-coin-random-date000219",
          "1-oz-palladium-bar-9999-fine-accredited-brands000194")
ANY = re.compile(r"varied-year|random-(?:date|year)|accredited-brand|elemetal|mixed-denominations")
PRODUCT = "https://www.collectpure.com/marketplace/product/"
# Pure's seller fee at the starting tier, read from its fee schedule on 2026-12-26. It comes off the payout.
FEES = {"gold": 0.0075, "silver": 0.01, "platinum": 0.01, "palladium": 0.01, "collectible": 0.015}


class PriceError(ApiError):
    pass


# ---- Turning a page into bids ------------------------------------------------------------------------------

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


# ---- Visiting the site -------------------------------------------------------------------------------------

def read_products(slugs: list[str], user_agent: str, pause: float = 1.0) -> dict[str, dict]:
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


def find(words: list[str], user_agent: str) -> list[str]:
    """Products whose name has every word. The ones for any date or maker come first, because most bids are there."""
    reply = httpx.get("https://www.collectpure.com/sitemap.xml", timeout=30, follow_redirects=True, headers={"User-Agent": user_agent})
    if reply.status_code != 200:
        raise PriceError(f"Pure refused the site map ({reply.status_code}).")
    slugs = re.findall(re.escape(PRODUCT) + r"([^<]+)</loc>", reply.text)
    found = [slug for slug in dict.fromkeys(slugs) if all(word.lower() in slug.lower().split("-") or
                                                          len(word) > 3 and word.lower() in slug.lower() for word in words)]
    return sorted(found, key=lambda slug: (not ANY.search(slug), "certified" in slug, bool(re.search(r"\b(?:19|20)\d\d", slug)), len(slug)))


# ---- The program -------------------------------------------------------------------------------------------

def read(args) -> list[dict]:
    agent = config.load()["source"]["user_agent"]
    words = [part for word in args.words for part in re.split(r"[^\w]+", word) if part]
    slugs = find(words, agent) if words else list(COMMON)
    args.found, rows = len(slugs), []
    for slug, product in read_products(slugs[:min(args.limit, 8)], agent).items():      # a page a second, so few pages
        bids = sorted(product.get("bids", {}).items(), key=lambda bid: -bid[1]["price"])
        rows.append({"title": product.get("title") or slug, "highest_bid": bids[0][1]["price"] if bids else None,
                     "bids": "; ".join(f"{name or 'any condition'} ${bid['price']:,.2f}, {bid['wanted']} wanted" for name, bid in bids) or None,
                     "problem": product.get("error"), "url": product["url"]})
    return sorted(rows, key=lambda row: row["highest_bid"] is None)


if __name__ == "__main__":
    program(ABOUT, read)
