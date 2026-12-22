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
import tempfile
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


def load(url: str) -> tuple[str, list[int]]:
    """The words a signed-in visitor would see on the page, and the error codes the site answered with, if any."""
    if window_open():
        raise BidError("The sign-in window is still open. Quit it with Cmd+Q, then try again.")
    # The log has addresses and answer codes. Chrome leaves cookies out of it, and it is deleted right after.
    with tempfile.TemporaryDirectory() as folder:
        log = Path(folder) / "net.json"
        try:
            done = subprocess.run(_chrome("--headless=new", "--virtual-time-budget=15000", f"--log-net-log={log}",
                                          "--dump-dom", url), capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired as error:
            raise BidError(f"{url} took too long to load") from error
        try:
            codes = refusals(json.loads(log.read_text()))
        except (OSError, ValueError):       # no log only means less detail in the error message
            codes = []
    return visible(done.stdout), codes


def refusals(log: dict) -> list[int]:
    """Error codes (400 and up) in the site's own answers. Other companies' trackers on the page do not count."""
    kinds = log["constants"]["logEventTypes"]
    urls, codes = {}, []
    for event in log["events"]:
        params, source = event.get("params") or {}, event["source"]["id"]
        if event["type"] == kinds["URL_REQUEST_START_JOB"] and "url" in params:
            urls[source] = params["url"]
        elif event["type"] == kinds["HTTP_TRANSACTION_READ_RESPONSE_HEADERS"] and params.get("headers"):
            code = int(params["headers"][0].split()[1])
            if code >= 400 and urls.get(source, "").startswith(SITE + "/"):
                codes.append(code)
    return codes


def visible(page: str) -> str:
    page = re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def parse_lot(text: str, lot_id: str, codes: list[int] = ()) -> dict:
    # Only this lot's own section: the rest of the page advertises other lots.
    section = re.search(rf"Lot # ?{lot_id}\b(.*?)Buyer's Premium", text)
    if not section:
        raise BidError(f"Lot {lot_id}: {why_missing(text, codes)}")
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


def why_missing(text: str, codes: list[int]) -> str:
    if 429 in codes or "too many requests" in text.lower():
        return "the site is limiting how often it can be read (Too Many Requests). Leave it alone for a while."
    if codes:
        return f"the site answered with error {', '.join(str(code) for code in sorted(set(codes)))}."
    return "the page loaded without the lot's details and the site reported no error. Its layout may have changed."


def current_bids(lot_ids: list[str]) -> list[dict]:
    """One row per lot. current_bid or shipping is None when the page shows no amount.

    The first lot that fails stops the reading, so a site that is refusing is not asked again. Lots already read are
    kept, and the rest come back with the reason in `error`. If nothing at all was read, this raises BidError.
    """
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
        try:
            text, codes = load(urls[lot_id])
            row = parse_lot(text, lot_id, codes)
        except BidError as error:
            if not rows:
                raise
            return rows + [{"lot_id": left, "current_bid": None, "shipping": None, "checked_at": None,
                            "error": str(error)} for left in lot_ids[number:]]
        rows.append(row | {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": None})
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
