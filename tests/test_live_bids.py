"""The wording matches a real signed-in lot page read on 2026-12-22. The amounts are made up."""
import json

import pytest

from broker import connectors, live_bids

PAGE = ("<script>var hidden = 999</script><p>Lot # 123</p> Closing: Current Bid: <b>{bid}</b> {button} Lot Details "
        "Weighs 3 g. Shipping Information {shipping} Bidding Information Starting Bid: $1.00 Bid Increment: $50.00 "
        "Bid Count: 9 High Bidder : x Buyer's Premium : 17% Featured Lots Current Bid: $5.00")


def read(**parts):
    return live_bids.parse_lot(live_bids.visible(PAGE.format(**parts)), "123")


def test_reads_bid_and_shipping():
    assert read(bid="$2,345.00", button="Bid Bid Count: 9 Bid Increment: $50.00", shipping="Estimated Shipping & Handling Fee : $24.95") == {
        "lot_id": "123", "current_bid": 2345.0, "shipping": 24.95}


def test_free_shipping_is_zero():
    assert read(bid="$80.00", button="Bid", shipping="Estimated Shipping & Handling Fee : Free Shipping!")["shipping"] == 0


def test_no_bid_yet_is_not_the_starting_bid_or_another_lots_bid():
    assert read(bid="-", button="Bid Bid Count: 0 Bid Increment: $50.00", shipping="Pickup only") == {
        "lot_id": "123", "current_bid": None, "shipping": None}


def test_signed_out_page_is_refused():
    with pytest.raises(live_bids.BidError, match="Not signed in"):
        read(bid="-", button="SIGN IN OR REGISTER TO BID", shipping="Sign in to see estimated shipping")


def test_broken_page_says_what_went_wrong():
    for code, reason in ((429, "Too Many Requests"), (500, "error 500"), (200, "layout may have changed")):
        with pytest.raises(live_bids.BidError, match=reason):
            live_bids.parse_lot("This website uses cookies", "123", code)


def test_pages_are_kept_apart_even_between_calls(monkeypatch):
    clock, slept = [100.0], []
    def sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(live_bids.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(live_bids.time, "sleep", sleep)
    monkeypatch.setattr(live_bids, "last_page", float("-inf"))
    live_bids.wait_turn()
    clock[0] += 1
    live_bids.wait_turn()
    assert slept == [0, live_bids.PAUSE - 1]


def test_a_failure_keeps_earlier_bids_and_stops(monkeypatch, tmp_path):
    lots = [{"lot_id": i, "url": f"{live_bids.SITE}/auctions/1/lot/{i}"} for i in ("1", "2", "3")]
    (tmp_path / "lots.json").write_text(json.dumps(lots))
    monkeypatch.setattr(live_bids.config, "DATA", tmp_path)
    monkeypatch.setattr(live_bids, "wait_turn", lambda: None)
    opened = []
    class Browser:
        def __enter__(self):
            return self
        def __exit__(self, *_):
            pass
        def load(self, url):
            opened.append(url[-1])
            page = PAGE.replace("123", url[-1]).format(bid="$80.00", button="Bid", shipping="Free Shipping!")
            return (200, live_bids.visible(page)) if url[-1] == "1" else (429, "")
    monkeypatch.setattr(live_bids, "Browser", Browser)
    first, *rest = live_bids.current_bids(["1", "2", "3"])
    assert first["current_bid"] == 80 and first["error"] is None and opened == ["1", "2"]
    assert all(row["current_bid"] is None and "Too Many Requests" in row["error"] for row in rest)
    with pytest.raises(live_bids.BidError, match="Too Many Requests"):
        live_bids.current_bids(["2"])


def test_sign_in_data_stays_outside_the_published_folder():
    assert not live_bids.PROFILE.is_relative_to(connectors.ROOT)


def test_bids_never_reach_the_price_researcher():
    access = connectors.for_researcher(connectors.load())
    assert not any("current_bids" in tool for tool in access.tools)
