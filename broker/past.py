"""What lots like these really sold for. An early bid under your limit proves little; a final price does.

Final prices come from finished auctions that K-BID and Matthew Bullock keep public. Metal moves between a past sale and
today, so each past sale is judged against what the buyer would have paid that day: today's bid, scaled by the metal
price on the day of the sale.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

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


def remember_prices(spot: dict[str, float]) -> dict[str, dict[str, float]]:
    days = load(DAYS) | {datetime.now(timezone.utc).date().isoformat(): spot}
    DAYS.write_text(json.dumps(dict(sorted(days.items())), indent=1))
    return days


def metal_then(days: dict[str, dict[str, float]], day: str, metal: str) -> float | None:
    """The metal price on that day, or on the last day before it with one. Never older than five days."""
    known = [d for d in sorted(days) if d <= day[:10] and days[d].get(metal)]
    if not known or (datetime.fromisoformat(day[:10]) - datetime.fromisoformat(known[-1])).days > 5:
        return None
    return days[known[-1]][metal]


def matched(lots: list[Lot]) -> list[tuple[Lot, Match]]:
    return [(lot, match) for lot in lots if lot.current_bid and isinstance(match := identify(lot), Match)]


def sales(lots: list[Lot], net_today, days: dict, spot: dict[str, float]) -> list[dict]:
    """One line per finished lot. `share` is everything the winner paid before shipping, as a share of what the buyer
    would have paid that day. A share of 1 means there was nothing left for you, even with free shipping."""
    out = []
    for lot, match in matched(lots):
        net, then = net_today(match), metal_then(days, lot.end_time, match.metal)
        if not net or not then or lot.premium_pct is None:
            continue
        paid = lot.current_bid * (1 + lot.premium_pct / 100)
        out.append({"site": lot.source, "metal": match.metal, "product": match.slug, "day": lot.end_time[:10],
                    "final": lot.current_bid, "share": round(paid / (net * then / spot[match.metal]), 4)})
    return out
