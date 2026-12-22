"""Reads open lots from usauctionbrokers.com catalog pages.

House rules, checked against the site on 2026-12-22:
- robots.txt allows catalog and lot pages; it disallows /api/, /admin/ and /asset/. We never call those.
- The site shows guests the title, description, starting bid, buyer's premium and end time. It says
  "sign in" for the current bid, bidders and shipping. The page code happens to contain some of those
  values, but they are held back from guests on purpose, so KEEP below leaves them out.
"""
from __future__ import annotations

import json
import re
import time

import httpx

from ..models import Lot

BASE = "https://usauctionbrokers.com"
STATE = re.compile(r"window\.__APOLLO_STATE__ = ")
# The only fields that are ever read from a lot.
KEEP = ("auction_lot_id", "auction_id", "title", "description_plain", "category_id", "premium",
        "starting_bid", "end_time", "is_no_sale", "is_past_end_time", "primary_image")


def parse_state(html: str) -> dict:
    match = STATE.search(html)
    if not match:
        raise ValueError("Page layout changed: no lot data found")
    return json.JSONDecoder().raw_decode(html[match.end():])[0]


def parse_lots(html: str) -> list[Lot]:
    state = parse_state(html)
    names = {c["category_id"]: c["path_name"].replace("\\", " > ").strip()
             for key, value in state.items() if key.startswith("Auction.")
             for c in value.get("category") or []}
    lots = []
    for key, value in state.items():
        if not key.startswith("AuctionLot."):
            continue
        raw = {k: value.get(k) for k in KEEP}
        if raw["is_no_sale"] or raw["is_past_end_time"]:
            continue
        premium = raw["premium"] or {}
        lots.append(Lot(
            source="usauctionbrokers",
            lot_id=str(raw["auction_lot_id"]),
            url=f"{BASE}/auctions/{raw['auction_id']}/lot/{raw['auction_lot_id']}",
            title=(raw["title"] or "").strip(),
            description=(raw["description_plain"] or "").strip(),
            category=names.get(str(raw["category_id"]), ""),
            premium_pct=premium.get("amount") if premium.get("type") == "fixed" and not premium.get("is_flat") else None,
            starting_bid=raw["starting_bid"],
            end_time=raw["end_time"] or "",
            image_url=(raw["primary_image"] or {}).get("url"),
        ))
    return lots


class USAuctionBrokers:
    name = "usauctionbrokers"

    def __init__(self, cfg: dict):
        self.delay = cfg["source"]["delay_seconds"]
        self.http = httpx.Client(timeout=40, follow_redirects=True,
                                 headers={"User-Agent": cfg["source"]["user_agent"]})

    def _get(self, url: str) -> str:
        time.sleep(self.delay)
        response = self.http.get(url)
        response.raise_for_status()
        return response.text

    def open_auctions(self) -> list[str]:
        ids = re.findall(r"/sitemap/auction/(\d+)", self._get(f"{BASE}/sitemap/auctions"))
        return list(dict.fromkeys(ids))

    def fetch(self, max_pages: int = 40) -> list[Lot]:
        found: dict[str, Lot] = {}
        for auction in self.open_auctions():
            for page in range(1, max_pages + 1):
                lots = parse_lots(self._get(f"{BASE}/auctions/{auction}?page={page}"))
                new = [lot for lot in lots if lot.lot_id not in found]
                if not new:
                    break
                found.update((lot.lot_id, lot) for lot in new)
        return list(found.values())
