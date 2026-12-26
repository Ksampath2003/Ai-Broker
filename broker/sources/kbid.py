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
from datetime import datetime, timedelta, timezone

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


def closing_time(left: str, now: datetime) -> str:
    """The site gives the time left, such as "1w 5d" or "1d 1h 55m"."""
    parts = {unit: int(number) for number, unit in re.findall(r"(\d+)\s*([wdhm])\b", left)}
    if not parts:
        return ""
    return (now + timedelta(weeks=parts.get("w", 0), days=parts.get("d", 0), hours=parts.get("h", 0),
                            minutes=parts.get("m", 0))).isoformat(timespec="minutes")


def parse_list(page: str, category: str, now: datetime | None = None) -> list[Lot]:
    now, lots = now or datetime.now(timezone.utc), []
    for part in re.split(r'(?=<h4 id="itemTitle\d+")', page)[1:]:
        link = re.search(r'href="(/auction/(\d+)/item/([^"?]+))', part)
        title = re.search(r"<strong>(.*?)</strong>", part, re.S)
        if not link or not title:
            continue
        image = re.search(r'<img[^>]+src="(https://[^"]+)"', part)
        text = words(part)
        about = re.search(r"No Connection! (.*?) ?Coins, Currency & Precious Metals >", text)
        left = re.search(r"Time Remaining: (.*?) No Connection!", text)
        lots.append(Lot(
            source="kbid", lot_id=f"{link[2]}-{link[3]}", url=BASE + link[1], title=words(title[1]),
            description=about[1] if about else "", category=f"Coins > {category}",
            end_time=closing_time(left[1], now) if left else "", image_url=image[1] if image else None,
            current_bid=amount(rf'id="lot_current_bid_[^>]*>\s*{MONEY}', part),
            next_bid=amount(rf'id="lot_next_required_bid_[^>]*>\s*{MONEY}', part),
            ships="Shipping Available" in part))
    return lots


def parse_sold(page: str, category: str) -> list[Lot]:
    """Finished lots. `current_bid` is then the final price and `end_time` is when the lot closed."""
    sold = []
    for part in re.split(r'(?=<h4 id="itemTitle\d+")', page)[1:]:
        text = words(part)
        closed = re.search(r"Began Closing: \w+ (\d+/\d+/\d{4})", text)
        if not closed or "Lot is Closed" not in text or re.search(r"reserve (?:has )?not", text, re.I):
            continue
        for lot in parse_list(part, category):
            if lot.current_bid:
                about = text.split("Lot is Closed", 1)[1].split("Coins, Currency & Precious Metals >")[0].strip()
                sold.append(lot.model_copy(update={
                    "end_time": datetime.strptime(closed[1], "%m/%d/%Y").date().isoformat(), "description": about}))
    return sold


def parse_closed_auctions(page: str, least: int) -> list[tuple[str, int]]:
    """(auction, category) for each finished auction holding at least that many coin or metal lots."""
    found = re.findall(r'href="/auction/(\d+)\?category_ids=(\d+)[^"]*"[^>]*>(.*?)</a>', page, re.S)
    return [(auction, int(number)) for auction, number, label in found
            if int(number) in CATEGORIES and (size := re.search(r"\((\d+)\)", words(label))) and int(size[1]) >= least]


def parse_premium(page: str) -> float | None:
    """The auction page states its rate as "Buyer's Premium Cap 15.00% $1,500.00": 15%, never more than $1,500."""
    return amount(r"Buyer.?s Premium Cap (\d+(?:\.\d+)?)%", words(page))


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
        """Open lots with their public bids. Pages that hold 50 lots with full descriptions keep the visits few."""
        found: dict[str, Lot] = {}
        for number, name in CATEGORIES.items():
            for page in range(1, max_pages + 1):
                lots = parse_list(self._get(f"/auction/search?search=Search&lot_list_format=full"
                                            f"&category_ids={number}&page={page}"), name)
                new = [lot for lot in lots if lot.lot_id not in found]
                if not new:
                    break
                found.update((lot.lot_id, lot) for lot in new)
        return list(found.values())

    def fetch_sold(self, known: set[str] = frozenset(), list_pages: int = 6, least: int = 10) -> list[Lot]:
        """What coin and bar lots really went for in recent auctions, leaving out the auctions already `known`.
        K-BID keeps finished auctions public."""
        auctions = [pair for page in range(1, list_pages + 1)
                    for pair in parse_closed_auctions(self._get(f"/auction/list/closed?&page={page}"), least)
                    if pair[0] not in known]
        found: dict[str, Lot] = {}
        for auction, number in dict.fromkeys(auctions):
            for page in range(1, 8):
                lots = parse_sold(self._get(f"/auction/{auction}?lot_list_format=full&category_ids={number}&page={page}"),
                                  CATEGORIES[number])
                new = [lot for lot in lots if lot.lot_id not in found]
                if not new:
                    break
                found.update((lot.lot_id, lot) for lot in new)
        return list(found.values())

    def add_premiums(self, lots: list[Lot]) -> None:
        """One visit per auction, so ask only for the auctions you care about."""
        rates: dict[str, float | None] = {}
        for lot in lots:
            auction = lot.lot_id.split("-")[0]
            if auction not in rates:
                rates[auction] = parse_premium(self._get(f"/auction/{auction}"))
            lot.premium_pct = rates[auction]
