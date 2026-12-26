"""Reads open coin and bar lots from k-bid.com, a US auction site that shows its current bids to everyone.

House rules, checked against the site on 2026-12-26:
- robots.txt allows every page and names AI crawlers as welcome. The terms do not mention automated reading.
- Pages load a few seconds apart under one honest name. A refusal stops the reading.
- Ask K-BID before running this every day.
"""
from __future__ import annotations

import html
import re
import time

import httpx

from ..models import Lot

BASE = "https://www.k-bid.com"
CATEGORIES = {10: "Coins", 12: "Precious Metals/Other"}
MONEY = r"\$([\d,]+(?:\.\d+)?)"


def words(fragment: str) -> str:
    fragment = re.sub(r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def amount(pattern: str, text: str) -> float | None:
    found = re.search(pattern, text, re.I | re.S)
    return float(found[1].replace(",", "")) if found else None


def parse_list(page: str, category: str) -> list[Lot]:
    lots = []
    for part in re.split(r'(?=<h4 id="itemTitle\d+")', page)[1:]:
        link = re.search(r'href="(/auction/(\d+)/item/([^"]+))"', part)
        title = re.search(r"<strong>(.*?)</strong>", part, re.S)
        if not link or not title:
            continue
        image = re.search(r'<img[^>]+src="(https://[^"]+)"', part)
        lots.append(Lot(
            source="kbid", lot_id=f"{link[2]}-{link[3]}", url=BASE + link[1], title=words(title[1]), description="",
            category=f"Coins > {category}", image_url=image[1] if image else None,
            current_bid=amount(rf'id="lot_current_bid_[^>]*>\s*{MONEY}', part),
            next_bid=amount(rf'id="lot_next_required_bid_[^>]*>\s*{MONEY}', part),
            ships="Shipping Available" in part))
    return lots


def add_details(lot: Lot, page: str) -> None:
    """The description, closing time and latest bids from the lot's own page."""
    text = words(page)
    if about := re.search(r"Lot Description: (.*?) Details Terms Directions", text):
        lot.description = about[1].strip()
    if closes := re.search(r"\b([A-Z][a-z]{2}, [A-Z][a-z]{2} \d{1,2}, \d{4} \d{1,2}:\d\d[ap]m [A-Z]{3})\b", text):
        lot.end_time = closes[1]
    lot.current_bid = amount(rf"Current Bid: {MONEY}", text) or lot.current_bid
    lot.next_bid = amount(rf"Next Required Bid: {MONEY}", text) or lot.next_bid


def parse_terms(page: str) -> dict:
    """What one auction adds to the winning bid. Premium is None when the page does not state exactly one."""
    text = words(page)
    rates = {float(rate) for rate in re.findall(r"(\d+(?:\.\d+)?)\s*% (?:online )?buyer.?s premium", text, re.I)}
    shipping = re.search(r"Shipping (?:& Handling|Terms|Information|Info).{0,700}", text, re.I)
    return {"premium_pct": rates.pop() if len(rates) == 1 else None, "shipping_words": shipping[0] if shipping else ""}


class KBid:
    name = "kbid"

    def __init__(self, cfg: dict):
        self.delay = max(3.0, cfg["source"]["delay_seconds"])
        self.http = httpx.Client(timeout=40, follow_redirects=True, headers={"User-Agent": cfg["source"]["user_agent"]})

    def _get(self, path: str) -> str:
        time.sleep(self.delay)
        response = self.http.get(BASE + path)
        response.raise_for_status()
        return response.text

    def fetch(self, max_pages: int = 20) -> list[Lot]:
        found: dict[str, Lot] = {}
        for number, name in CATEGORIES.items():
            for page in range(1, max_pages + 1):
                lots = parse_list(self._get(f"/auction/search?search=Search&category_ids={number}&page={page}"), name)
                new = [lot for lot in lots if lot.lot_id not in found]
                if not new:
                    break
                found.update((lot.lot_id, lot) for lot in new)
        return list(found.values())

    def detail(self, lots: list[Lot]) -> dict[str, dict]:
        """Fills in the chosen lots, and returns each auction's terms by auction id."""
        terms: dict[str, dict] = {}
        for lot in lots:
            auction = lot.lot_id.split("-")[0]
            if auction not in terms:
                terms[auction] = parse_terms(self._get(f"/auction/{auction}"))
            lot.premium_pct = terms[auction]["premium_pct"]
            add_details(lot, self._get(lot.url.removeprefix(BASE)))
        return terms
