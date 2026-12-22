"""Reads current bids and shipping from usauctionbrokers.com through your own signed-in account. It only looks.

The site shows bids to signed-in members only. You sign in yourself, once, in a separate Chrome window:

    .venv/bin/python -m broker.live_bids

That window keeps its own profile outside this folder, so nothing about your sign-in is ever published, and this code
never sees your password. Later reads open the same profile in the background, load a lot's page and take the values
printed on it. Nothing here can press a button, so it cannot bid.
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROFILE = Path.home() / "Library" / "Application Support" / "Broker" / "usauctionbrokers-chrome"
SITE = "https://usauctionbrokers.com"
SIGN_IN = "Not signed in to usauctionbrokers.com. Run this and sign in: .venv/bin/python -m broker.live_bids"
MAX_LOTS = 20              # each lot is one page load, a few seconds apart
MONEY = r"\$\s*([\d,]+(?:\.\d+)?)"


class BidError(Exception):
    pass


def _chrome(*args: str) -> list[str]:
    PROFILE.mkdir(parents=True, exist_ok=True)
    PROFILE.chmod(0o700)
    return [CHROME, f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check", *args]


def window_open() -> bool:
    """Chrome allows one running copy per profile. Its lock is a link named <computer>-<process id>."""
    lock = PROFILE / "SingletonLock"
    if not lock.is_symlink():
        return False
    try:
        os.kill(int(os.readlink(lock).rsplit("-", 1)[1]), 0)
    except (ValueError, IndexError, ProcessLookupError):
        return False
    return True


def page_text(url: str) -> str:
    """The words a signed-in visitor would see on the page."""
    if window_open():
        raise BidError("The sign-in window is still open. Quit it with Cmd+Q, then try again.")
    try:
        done = subprocess.run(_chrome("--headless=new", "--virtual-time-budget=15000", "--dump-dom", url),
                              capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as error:
        raise BidError(f"{url} took too long to load") from error
    return visible(done.stdout)


def visible(page: str) -> str:
    page = re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def parse_lot(text: str, lot_id: str) -> dict:
    # Only this lot's own section: the rest of the page advertises other lots.
    section = re.search(rf"Lot # ?{lot_id}\b(.*?)Buyer's Premium", text)
    if not section:
        raise BidError(f"Lot {lot_id}: the page did not load as expected. The site may be busy or its layout changed.")
    words = section.group(1)
    if re.search(r"sign in (or register|to (see|view))", words, re.I):
        raise BidError(SIGN_IN)
    bid = re.search(rf"Current Bid ?:? ?{MONEY}", words, re.I)
    shipping = re.search(r"Shipping Information(.*?)Bidding Information", words, re.I)
    shipping = shipping.group(1) if shipping else ""
    fee = re.search(MONEY, shipping)
    return {"lot_id": lot_id,
            "current_bid": float(bid.group(1).replace(",", "")) if bid else None,
            "shipping": float(fee.group(1).replace(",", "")) if fee else 0.0 if "free shipping" in shipping.lower() else None}


def current_bids(lot_ids: list[str]) -> list[dict]:
    """One row per lot. current_bid or shipping is None when the page shows no amount."""
    if len(lot_ids) > MAX_LOTS:
        raise BidError(f"Ask for at most {MAX_LOTS} lots at a time, to go easy on the site.")
    saved = config.DATA / "lots.json"
    urls = {lot["lot_id"]: lot["url"] for lot in json.loads(saved.read_text())} if saved.exists() else {}
    if unknown := [lot for lot in lot_ids if lot not in urls]:
        raise BidError(f"Unknown lots {', '.join(unknown)}. Run: python -m broker scan")
    delay, rows = config.load()["source"]["delay_seconds"], []
    for number, lot_id in enumerate(lot_ids):
        if not urls[lot_id].startswith(f"{SITE}/auctions/"):
            raise BidError(f"Lot {lot_id} is not on usauctionbrokers.com")
        if number:
            time.sleep(delay)
        rows.append(parse_lot(page_text(urls[lot_id]), lot_id)
                    | {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return rows


def sign_in() -> None:
    if window_open():
        raise SystemExit("The sign-in window is already open.")
    print("A new Chrome window is opening. Sign in there, then press Cmd+Q in that window.", flush=True)
    subprocess.run(_chrome(f"{SITE}/account"), stderr=subprocess.DEVNULL)
    lots = json.loads((config.DATA / "lots.json").read_text())
    try:
        row = current_bids([lots[0]["lot_id"]])[0]
    except BidError as error:
        raise SystemExit(str(error))
    print(f"Signed in. Test read of lot {row['lot_id']}: bid {row['current_bid']}, shipping {row['shipping']}")


if __name__ == "__main__":
    sign_in()
