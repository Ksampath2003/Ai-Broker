"""Shared by every program in this folder: asking a site, and printing the answer. It reads no database itself.

Every program takes the same options:
    words        what to look for, such as: silver eagle
    --limit 20   the most rows to show
    --json       the same answer as JSON, for an agent or another program
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from broker import config
from broker.models import Lot

TIMEOUT = 20
EASTERN = ZoneInfo("America/New_York")


class ApiError(RuntimeError):
    """The database had nothing to give. The message says why, so nobody mistakes a failure for "worth nothing"."""


@dataclass
class About:
    """What one database is. `python -m databases` prints these."""
    name: str                   # what people call it
    site: str                   # where it lives
    gives: str                  # what you learn from it
    ask: str = "words to look for, such as: silver eagle"
    keys: tuple[str, ...] = ()  # names of the keys it needs in .env
    sign_in: str = ""           # how to sign in, when it needs your account
    off: str = ""               # why it is switched off
    finished: bool = False      # it can also show what finished lots sold for

    @property
    def state(self) -> str:
        if self.off:
            return "off"
        if missing := [name for name in self.keys if not os.environ.get(name)]:
            return "needs " + " and ".join(missing)
        return "needs your sign-in" if self.sign_in else "ready"


# ---- Asking ------------------------------------------------------------------------------------------------

def key(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ApiError(f"{name} is not set in .env")
    return value


def get_json(url: str, **kwargs) -> dict:
    try:
        reply = httpx.get(url, timeout=TIMEOUT, follow_redirects=True, **kwargs)
    except httpx.HTTPError as error:
        raise ApiError(f"could not reach {httpx.URL(url).host}: {type(error).__name__}") from error
    if reply.status_code != 200:
        reason = {401: "the key was refused", 403: "the key was refused", 429: "the free limit is used up"}
        raise ApiError(f"{httpx.URL(url).host} said {reply.status_code}: {reason.get(reply.status_code, 'no data')}")
    try:
        return reply.json()
    except ValueError as error:
        raise ApiError(f"{httpx.URL(url).host} did not return JSON") from error


def recent(name: str, fetch, fresh: bool = False, minutes: int = 10) -> tuple[list[Lot], str]:
    """A whole catalog takes a few minutes to read politely. Questions asked close together share one reading.

    Returns the lots and when they were read, which every answer shows."""
    path = config.DATA / "reads" / f"{name}.json"
    now = datetime.now(timezone.utc)
    if path.exists() and not fresh:
        saved = json.loads(path.read_text())
        if now - datetime.fromisoformat(saved["read_at"]) < timedelta(minutes=minutes):
            return [Lot.model_validate(row) for row in saved["lots"]], saved["read_at"]
    lots = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"read_at": now.isoformat(timespec="seconds"), "lots": [lot.model_dump() for lot in lots]}))
    return lots, now.isoformat(timespec="seconds")


# ---- Answering ---------------------------------------------------------------------------------------------

def eastern(moment: str) -> str:
    """A time people can read. A plain date is left alone."""
    return f"{datetime.fromisoformat(moment).astimezone(EASTERN):%b %-d, %-I:%M %p} Eastern" if "T" in moment else moment


def matching(lots: list[Lot], words: list[str]) -> list[Lot]:
    """Lots whose title or description has every word."""
    return [lot for lot in lots if all(re.search(rf"\b{re.escape(word)}", lot.text, re.I) for word in words)]


def lot_row(lot: Lot, finished: bool = False) -> dict:
    """One auction lot in plain names. A finished lot has a final price where an open one has bids."""
    row = {"title": lot.title, "lot": lot.lot_id}
    if finished:
        row |= {"final_price": lot.current_bid, "closed": eastern(lot.end_time)}
    else:
        row |= {"current_bid": lot.current_bid, "next_bid": lot.next_bid, "starting_bid": lot.starting_bid,
                "closes": eastern(lot.end_time), "shipping": lot.shipping}
    return row | {"buyers_premium_pct": lot.premium_pct, "url": lot.url}


def show(answer: dict) -> str:
    """The answer as text: one line for the item, one for its numbers, one for its link."""
    lines = [f"{answer['database']} ({answer['site']}), read {eastern(answer['read_at'])}"]
    if answer.get("error"):
        return "\n".join([*lines, f"No answer: {answer['error']}"])
    lines.append(f"{answer['found']} found, {len(answer['rows'])} shown")
    if answer.get("note"):
        lines.append(f"Note: {answer['note']}")
    for row in answer["rows"]:
        facts = [f"{name.replace('_', ' ')}: {value}" for name, value in row.items() if value is not None and name not in ("title", "url")]
        lines += ["", str(row.get("title")), "  " + ", ".join(facts)] + ([f"  {row['url']}"] if row.get("url") else [])
    return "\n".join(lines)


def program(about: About, read) -> None:
    """The command line of one database. `read(args)` gives the rows, or (rows, when they were read). It sets args.found
    when more matched than it opened, and args.note when part of the answer is missing."""
    parser = argparse.ArgumentParser(description=f"{about.name}: {about.gives}")
    parser.add_argument("words", nargs="*", help=about.ask)
    parser.add_argument("--limit", type=int, default=20, help="the most rows to show")
    parser.add_argument("--json", action="store_true", help="answer in JSON")
    parser.add_argument("--fresh", action="store_true", help="read the site again even if it was read in the last 10 minutes")
    if about.finished:
        parser.add_argument("--finished", action="store_true", help="what finished lots sold for, instead of open lots")
    args = parser.parse_args()
    config.load_env()
    answer = {"database": about.name, "site": about.site, "read_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        if about.off:
            raise ApiError(f"This database is switched off. {about.off}")
        rows = read(args)
        if isinstance(rows, tuple):
            rows, answer["read_at"] = rows
        answer |= {"found": getattr(args, "found", len(rows)), "rows": rows[:args.limit]}
        if note := getattr(args, "note", ""):
            answer["note"] = note
    except (ApiError, httpx.HTTPError, ValueError) as error:
        answer["error"] = str(error) or type(error).__name__
    print(json.dumps(answer, indent=1) if args.json else show(answer))
    sys.exit(1 if "error" in answer else 0)
