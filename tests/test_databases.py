"""Every database has one program that says what it reads, and an agent can run it. No site is visited here."""
import argparse
import asyncio
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from importlib import import_module

import pytest

from broker import config, connectors
from broker.models import Lot
from databases import NAMES, common, kbid, pure
from databases.__main__ import listing

FOLDER = config.ROOT / "databases"


def lot(title="1 oz Silver Round", **more):
    return Lot(**{"source": "kbid", "lot_id": "1-2", "url": "https://www.k-bid.com/auction/1/item/2", "title": title,
                  "description": "", "current_bid": 40.0, "next_bid": 41.0, "end_time": "2026-12-29T00:00:00Z", "ships": True} | more)


def args(*words, **more):
    return argparse.Namespace(**{"words": list(words), "limit": 20, "finished": False, "fresh": False} | more)


def test_every_program_is_listed_and_every_file_is_a_program():
    files = {path.stem for path in FOLDER.glob("*.py")} - {"__init__", "__main__", "common"}
    table = (FOLDER / "README.md").read_text()
    assert files == set(NAMES) and all(f"[{name}.py]({name}.py)" in table for name in NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_every_program_says_what_it_reads(name):
    module = import_module(f"databases.{name}")
    for heading in ("DATABASE:", "WHAT YOU GET", "WHAT IT READS", "KEY OR SIGN-IN", "RUN IT"):
        assert heading in module.__doc__
    assert module.ABOUT.site in module.__doc__ and callable(module.read)


def test_the_list_says_what_is_missing(monkeypatch):
    monkeypatch.delenv("PCGS_API_TOKEN", raising=False)
    states = {row["database"]: row["state"] for row in listing()}
    assert (states["kbid"], states["pcgs"], states["ebay"]) == ("ready", "needs PCGS_API_TOKEN", "off")
    assert states["usauctionbrokers_bids"] == "needs your sign-in"


def answer(capsys, about, read, *options):
    sys.argv = ["program", *options]
    with pytest.raises(SystemExit) as done:
        common.program(about, read)
    return done.value.code, capsys.readouterr().out


def test_an_answer_shows_the_count_the_time_and_the_link(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", [])
    code, text = answer(capsys, kbid.ABOUT, lambda a: ([common.lot_row(lot()), common.lot_row(lot())], "2026-12-26T23:00:00+00:00"), "--limit", "1")
    assert code == 0 and "read Dec 26, 6:00 PM Eastern" in text and "2 found, 1 shown" in text
    assert "closes: Dec 28, 7:00 PM Eastern" in text and "https://www.k-bid.com/auction/1/item/2" in text


def test_a_failure_is_an_error_and_never_an_empty_answer(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", [])

    def refuse(a):
        raise common.ApiError("the site refused")
    code, text = answer(capsys, kbid.ABOUT, refuse, "--json")
    assert code == 1 and json.loads(text)["error"] == "the site refused" and "rows" not in json.loads(text)


def test_a_switched_off_database_is_not_asked(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", [])
    code, text = answer(capsys, import_module("databases.ebay").ABOUT, lambda a: pytest.fail("it was asked"))
    assert code == 1 and "switched off" in text


def test_a_reading_is_shared_for_ten_minutes_and_keeps_its_time(monkeypatch, tmp_path):
    monkeypatch.setattr(common.config, "DATA", tmp_path)
    reads = []

    def fetch():
        reads.append(1)
        return [lot()]
    _, first = common.recent("x", fetch)
    assert common.recent("x", fetch)[1] == first and len(reads) == 1
    common.recent("x", fetch, fresh=True)
    path = tmp_path / "reads" / "x.json"
    old = (datetime.now(timezone.utc) - timedelta(minutes=11)).isoformat()
    path.write_text(json.dumps(json.loads(path.read_text()) | {"read_at": old}))
    assert common.recent("x", fetch)[1] != old and len(reads) == 3


def test_every_word_must_match_from_its_start():
    lots = [lot("2011 American Silver Eagle"), lot("Beagle silver pin"), lot("American Eagles, silver")]
    assert [found.title for found in common.matching(lots, ["silver", "eagle"])] == ["2011 American Silver Eagle", "American Eagles, silver"]


def test_kbid_leaves_out_pickup_only_lots(monkeypatch):
    monkeypatch.setattr(kbid.KBid, "fetch", lambda self, phrase: [lot(), lot(ships=False, lot_id="9")])
    monkeypatch.setattr(kbid.KBid, "add_premiums", lambda self, lots: None)
    assert [row["lot"] for row in kbid.read(args("silver"))] == ["1-2"]


def test_pure_puts_the_products_with_the_most_buyers_first(monkeypatch):
    names = ["2024-1-oz-silver-eagle", "1-oz-silver-eagle-ngc-certified", "silver-eagle-varied-year", "gold-eagle-random-date"]
    page = "".join(f"<loc>{pure.PRODUCT}{name}</loc>" for name in names)
    monkeypatch.setattr(pure.httpx, "get", lambda *a, **k: pure.httpx.Response(200, text=page))
    assert pure.find(["silver", "eagle"], "x") == ["silver-eagle-varied-year", "2024-1-oz-silver-eagle", "1-oz-silver-eagle-ngc-certified"]


def test_only_the_informer_can_run_the_programs():
    servers = connectors.load()
    informer, researcher = connectors.for_informer(servers), connectors.for_researcher(servers)
    assert set(informer.tools) == {"mcp__databases__list_databases", "mcp__databases__current_info"}
    assert "databases" not in researcher.config["mcpServers"] and not any("databases" in tool for tool in researcher.tools)


def test_an_agent_can_list_the_databases_and_hears_why_one_has_no_answer():
    from mcp import Client, StdioServerParameters
    launch = connectors._launch(connectors.load()["databases"])

    async def ask():
        async with Client(StdioServerParameters(**launch)) as client:
            return [await client.call_tool("list_databases", {}),
                    await client.call_tool("current_info", {"database": "ebay", "words": "ring"}),
                    await client.call_tool("current_info", {"database": "../secrets"})]
    listed, off, unknown = asyncio.run(ask())
    assert "Matthew Bullock" in listed.content[0].text + json.dumps(listed.structured_content or {})
    assert off.is_error and "switched off" in off.content[0].text
    assert unknown.is_error and "no database called" in unknown.content[0].text


def test_words_can_never_act_as_an_option():
    done = subprocess.run([sys.executable, "-m", "databases.ebay", "--json", "--", "--limit", "x"], cwd=config.ROOT, capture_output=True, text=True)
    assert "switched off" in json.loads(done.stdout)["error"]


def refusing(monkeypatch, tmp_path, refused_at):
    """A site with two open sales that refuses one of them."""
    from databases import bullock
    monkeypatch.setattr(common.config, "DATA", tmp_path)
    monkeypatch.setattr(bullock.Bullock, "open_sales", lambda self: ["/auctions/1-coin", "/auctions/2-coin"])

    def read(self, sale):
        if sale == refused_at:
            raise bullock.httpx.HTTPStatusError("no", request=None, response=bullock.httpx.Response(429))
        return [lot(source="bullock", shipping=0.0)]
    monkeypatch.setattr(bullock.Bullock, "read", read)
    return bullock


def test_a_refusal_halfway_keeps_what_was_read_and_says_what_is_missing(monkeypatch, tmp_path):
    asked = args("silver")
    rows, _ = refusing(monkeypatch, tmp_path, "/auctions/2-coin").read(asked)
    assert len(rows) == 1 and "429" in asked.note and "2-coin" in asked.note


def test_a_refusal_at_the_start_is_an_error(monkeypatch, tmp_path):
    with pytest.raises(common.ApiError, match="refused"):
        refusing(monkeypatch, tmp_path, "/auctions/1-coin").read(args("silver"))
