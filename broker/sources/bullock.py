"""Reads coin and bar lots from bullockauctioneers.com (Matthew Bullock Auctioneers, Ottawa, Illinois).

House rules, checked against the site on 2026-12-26:
- robots.txt closes /api, /asset, /admin and any link that searches, filters, sorts or sets a page size, and asks for one
  request a second. Only auction pages and their ?page= links are read, 1.5 seconds apart.
- The terms do not mention automated reading or copying.
- Every visitor sees the current bid, and the final price once a lot has closed. Both are the same field here.
"""
from __future__ import annotations

import re
import time

import httpx

from ..models import Lot
from .kbid import words
from .usauctionbrokers import parse_state

BASE = "https://www.bullockauctioneers.com"
KEEP = ("auction_lot_id", "auction_id", "title", "description", "winning_bid_amount", "required_bid", "starting_bid",
        "end_time", "is_no_sale", "is_past_end_time", "hide_winning_info", "has_reserve", "reserve_met", "primary_image")


def parse_premium(text: str) -> float | None:
    """The sale states it as "10% on invoices under $10,000", or in its name as "10% BP"."""
    found = re.search(r"(\d+(?:\.\d+)?)% on invoices under", text) or re.search(r"(\d+(?:\.\d+)?)% BP\b", text)
    return float(found[1]) if found else None


def free_shipping(text: str) -> bool:
    """Some sales ship free only from 15 lots up. That does not count, because one lot alone would still pay."""
    return bool(re.search(r"free shipping on (?:every|all) invoices?\b(?! with)", text, re.I))


def parse_lots(page: str, closed: bool = False) -> list[Lot]:
    lots, text = [], words(page)
    premium, free = parse_premium(text), free_shipping(text)
    for key, value in parse_state(page).items():
        if not key.startswith("AuctionLot."):
            continue
        raw = {name: value.get(name) for name in KEEP}
        if raw["is_no_sale"] or raw["hide_winning_info"] or bool(raw["is_past_end_time"]) != closed:
            continue
        if raw["has_reserve"] and not raw["reserve_met"]:
            continue
        lots.append(Lot(
            source="bullock", lot_id=f"b{raw['auction_lot_id']}",
            url=f"{BASE}/auctions/{raw['auction_id']}/lot/{raw['auction_lot_id']}", title=(raw["title"] or "").strip(),
            description=words(raw["description"] or ""), category="Coins > Bullion", premium_pct=premium,
            starting_bid=raw["starting_bid"], current_bid=raw["winning_bid_amount"], next_bid=raw["required_bid"],
            end_time=raw["end_time"] or "", image_url=(raw["primary_image"] or {}).get("url"),
            shipping=0.0 if free else None, ships=True))
    return lots


def parse_auctions(page: str) -> list[str]:
    """Links to the bullion and coin sales on a list page."""
    links = re.findall(r'href="(/auctions/\d+-[^"/?]+)"', page)
    return [link for link in dict.fromkeys(links) if re.search(r"bullion|coin", link)]


class Bullock:
    name = "bullock"

    def __init__(self, cfg: dict):
        self.delay = max(1.5, cfg["source"]["delay_seconds"])
        self.http = httpx.Client(timeout=40, follow_redirects=True, headers={"User-Agent": cfg["source"]["user_agent"]})

    def _get(self, path: str) -> str:
        time.sleep(self.delay)
        response = self.http.get(BASE + path)
        response.raise_for_status()
        return response.text

    def read(self, auction: str, closed: bool = False, max_pages: int = 60) -> list[Lot]:
        found: dict[str, Lot] = {}
        for page in range(1, max_pages + 1):
            lots = parse_lots(self._get(f"{auction}?page={page}"), closed)
            new = [lot for lot in lots if lot.lot_id not in found]
            if not new:
                break
            found.update((lot.lot_id, lot) for lot in new)
        return list(found.values())

    def fetch(self) -> list[Lot]:
        return [lot for auction in parse_auctions(self._get("/auctions")) for lot in self.read(auction)]

    def fetch_sold(self, known: set[str] = frozenset(), sales: int = 2) -> list[Lot]:
        """Final prices from the latest finished sales, leaving out the ones already `known`."""
        latest = parse_auctions(self._get("/past-auctions"))[:sales]
        return [lot for auction in latest if re.search(r"\d+", auction)[0] not in known
                for lot in self.read(auction, closed=True)]
