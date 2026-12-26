"""What lots like these really sold for. An early bid under your limit proves little; a final price does.

Final prices come from finished auctions that K-BID and Matthew Bullock keep public. Metal moves between a past sale and
today, so each past sale is judged against what the buyer would have paid that day: today's bid, scaled by the metal
price on the day of the sale.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import config
from .match import Match, identify
from .models import Lot

SOLD, DAYS = config.DATA / "sold.json", config.DATA / "metal_days.json"


def load(path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def remember(lots: list[Lot]) -> list[Lot]:
    """Adds finished lots to the ones already saved, so the evidence grows with every run."""
    config.DATA.mkdir(exist_ok=True)
    saved = load(SOLD) | {lot.lot_id: lot.model_dump() for lot in lots}
    SOLD.write_text(json.dumps(saved))
    return [Lot.model_validate(row) for row in saved.values()]


def add_new(site) -> list[Lot]:
    """Reads the finished auctions of one site that are not saved yet, and gives back every finished lot saved for it."""
    known = {re.search(r"/auctions?/(\d+)", lot.url)[1] for lot in remember([])}
    return [lot for lot in remember(site.fetch_sold(known)) if lot.source == site.name]


def remember_prices(spot: dict[str, float]) -> dict[str, dict[str, float]]:
    days = load(DAYS) | {datetime.now(timezone.utc).date().isoformat(): spot}
    DAYS.write_text(json.dumps(dict(sorted(days.items())), indent=1))
    return days


def sale_day(lot: Lot) -> str:
    """The day the lot closed, on US Eastern time. An evening sale is already the next day in UTC."""
    if "T" not in lot.end_time:
        return lot.end_time
    return datetime.fromisoformat(lot.end_time).astimezone(ZoneInfo("America/New_York")).date().isoformat()


def metal_then(days: dict[str, dict[str, float]], day: str, metal: str) -> float | None:
    """The metal price on that day, or on the last day before it with one. Never older than five days."""
    known = [d for d in sorted(days) if d <= day and days[d].get(metal)]
    if not known or (datetime.fromisoformat(day) - datetime.fromisoformat(known[-1])).days > 5:
        return None
    return days[known[-1]][metal]


def matched(lots: list[Lot]) -> list[tuple[Lot, Match]]:
    return [(lot, match) for lot in lots if lot.current_bid and isinstance(match := identify(lot), Match)]


def sales(lots: list[Lot], net_today, days: dict, spot: dict[str, float]) -> list[dict]:
    """One line per finished lot. `share` is everything the winner paid before shipping, as a share of what the buyer
    would have paid that day. A share of 1 means there was nothing left for you, even with free shipping."""
    out = []
    for lot, match in matched(lots):
        day = sale_day(lot)
        net, then = net_today(match), metal_then(days, day, match.metal)
        if not net or not then or lot.premium_pct is None:
            continue
        value = net * then / spot[match.metal]
        out.append({"site": lot.source, "kind": match.kind, "metal": match.metal, "day": day, "value": round(value, 2), "shipping": lot.shipping,
                    "share": round(lot.current_bid * (1 + lot.premium_pct / 100) / value, 4)})
    return out
