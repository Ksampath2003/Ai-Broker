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
import select
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROFILE = Path.home() / "Library" / "Application Support" / "Broker" / "usauctionbrokers-chrome"
SITE = "https://usauctionbrokers.com"
SIGN_IN = "Not signed in to usauctionbrokers.com. Run this and sign in: .venv/bin/python -m broker.live_bids"
MAX_LOTS = 20              # lots per call
PAUSE = 4.0                # seconds between pages. The site answers about one request a second
PAGE_SECONDS = 40          # give up on a page after this long
last_page = float("-inf")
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


class Browser:
    """Your signed-in Chrome, running out of sight, for loading pages one at a time.

    It asks the site for the page itself and nothing else: scripts are off, so the page's own follow-up requests never
    happen. That matters because the site answers about one request a second and refuses the rest. With scripts on, a
    single page made several requests at once, one was refused, and the page went blank.
    """

    def __enter__(self) -> Browser:
        if window_open():
            raise BidError("The sign-in window is open, or another read is running. Quit that window with Cmd+Q, or "
                           "wait for the other read, then try again.")
        # Chrome takes commands on file 3 and answers on file 4. Nothing listens on the network.
        commands, self.commands = os.pipe()
        self.answers, answers = os.pipe()
        chrome = _chrome("--headless=new", "--remote-debugging-pipe", "--blink-settings=imagesEnabled=false", "about:blank")
        self.process = subprocess.Popen(["sh", "-c", f'exec "$0" "$@" 3<&{commands} 4>&{answers}', *chrome],
                                        pass_fds=(commands, answers), stderr=subprocess.DEVNULL)
        os.close(commands)
        os.close(answers)
        self.buffer, self.events, self.number, self.tab = b"", [], 0, None
        try:
            target = self.ask("Target.createTarget", url="about:blank")["targetId"]
            self.tab = self.ask("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
            self.ask("Network.enable")
            self.ask("Emulation.setScriptExecutionDisabled", value=True)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        # Closing the pipe makes Chrome quit and save its profile.
        os.close(self.commands)
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(10)
        os.close(self.answers)

    def receive(self, deadline: float) -> dict:
        while b"\0" not in self.buffer:
            ready, _, _ = select.select([self.answers], [], [], max(0, deadline - time.monotonic()))
            chunk = os.read(self.answers, 1 << 16) if ready else b""
            if not chunk:
                raise BidError("Chrome stopped answering or the page took too long to load.")
            self.buffer += chunk
        message, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(message)

    def ask(self, method: str, **params) -> dict:
        self.number += 1
        message = {"id": self.number, "method": method, "params": params} | ({"sessionId": self.tab} if self.tab else {})
        os.write(self.commands, json.dumps(message).encode() + b"\0")
        deadline = time.monotonic() + PAGE_SECONDS
        while (reply := self.receive(deadline)).get("id") != self.number:
            self.events.append(reply)
        if "error" in reply:
            raise BidError(f"Chrome could not do {method}: {reply['error'].get('message')}")
        return reply["result"]

    def load(self, url: str) -> tuple[int, str]:
        """The site's answer code and the words a signed-in visitor would see."""
        self.events.clear()
        page = self.ask("Page.navigate", url=url)
        if page.get("errorText"):
            raise BidError(f"{url} could not be opened: {page['errorText']}")
        code, deadline = 0, time.monotonic() + PAGE_SECONDS
        while True:
            event = self.events.pop(0) if self.events else self.receive(deadline)
            about = event.get("params") or {}
            if about.get("requestId") != page["loaderId"]:
                continue
            if event["method"] == "Network.responseReceived":
                code = about["response"]["status"]
            elif event["method"] == "Network.loadingFailed":
                raise BidError(f"{url} could not be opened: {about.get('errorText')}")
            elif event["method"] == "Network.loadingFinished":
                break
        body = self.ask("Network.getResponseBody", requestId=page["loaderId"])["body"]
        self.ask("Page.stopLoading")
        return code, visible(body)


def visible(page: str) -> str:
    page = re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def parse_lot(text: str, lot_id: str, code: int = 200) -> dict:
    if code == 429:
        raise BidError(f"Lot {lot_id}: the site is limiting how often it can be read (Too Many Requests). Leave it "
                       "alone for a while.")
    if code != 200:
        raise BidError(f"Lot {lot_id}: the site answered with error {code}.")
    # Only this lot's own section: the rest of the page advertises other lots.
    section = re.search(rf"Lot # ?{lot_id}\b(.*?)Buyer's Premium", text)
    if not section:
        raise BidError(f"Lot {lot_id}: the page loaded without the lot's details. Its layout may have changed.")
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
    if other := [lot for lot in lot_ids if not urls[lot].startswith(f"{SITE}/auctions/")]:
        raise BidError(f"Not on usauctionbrokers.com: {', '.join(other)}")
    if not lot_ids:
        return []
    rows = []
    with Browser() as browser:
        for number, lot_id in enumerate(lot_ids):
            wait_turn()
            try:
                code, text = browser.load(urls[lot_id])
                row = parse_lot(text, lot_id, code)
            except BidError as error:
                if not rows:
                    raise
                return rows + [{"lot_id": left, "current_bid": None, "shipping": None, "checked_at": None,
                                "error": str(error)} for left in lot_ids[number:]]
            rows.append(row | {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": None})
    return rows


def wait_turn() -> None:
    """Keeps pages PAUSE seconds apart, also between one call and the next."""
    global last_page
    time.sleep(max(0, last_page + PAUSE - time.monotonic()))
    last_page = time.monotonic()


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
