import json

import pytest

from broker import buylist, config, past
from broker.match import Match, Skip, identify
from broker.models import Lot
from broker.sources import bullock
from broker.sources.kbid import parse_closed_auctions, parse_sold

CFG = config.load(config.ROOT / "none.toml")
SPOT = {"gold": 3600.0, "silver": 40.0}
DAYS = {"2026-12-11": {"silver": 50.0}, "2026-12-16": {"silver": 44.0}, "2026-12-22": {"silver": 40.0, "gold": 3600.0}}


def sold(title="1 oz .999 Fine Silver Round", final=40.0, day="2026-12-22", **more):
    return Lot(**{"source": "bullock", "lot_id": "b1", "url": "https://www.bullockauctioneers.com/auctions/9/lot/1",
                  "title": title, "description": "", "current_bid": final, "premium_pct": 10, "end_time": day, "shipping": 0.0} | more)


def closed_lot(text):
    return ('<h4 id="itemTitle1"><a href="/auction/67851/item/644"><strong>1922 Peace Dollar</strong></a></h4> Shipping Available'
            f' <span id="lot_current_bid_1">$41.50</span> Began Closing: Sunday 12/20/2026 7:00 PM CST {text} a worn coin'
            ' Coins, Currency &amp; Precious Metals &gt; Coins')


def test_kbid_final_prices():
    [found] = parse_sold(closed_lot("Lot is Closed"), "Coins")
    assert (found.lot_id, found.current_bid, found.end_time, found.description) == ("67851-644", 41.5, "2026-12-20", "a worn coin")


@pytest.mark.parametrize("text", ["Lot is Closed Reserve not met", "Time Remaining: 2h"])
def test_a_kbid_lot_that_did_not_sell_is_no_evidence(text):
    assert parse_sold(closed_lot(text), "Coins") == []


def test_finished_kbid_auctions_with_enough_coins():
    page = ('<a href="/auction/1?category_ids=10&search=Search">Coins (250)</a><a href="/auction/2?category_ids=10&search=Search">'
            'Coins (3)</a><a href="/auction/3?category_ids=32&search=Search">Farm Attachments (80)</a>')
    assert parse_closed_auctions(page, 10) == [("1", 10)]


def bullock_page(note="FREE SHIPPING ON EVERY INVOICE!", **lot):
    raw = {"auction_lot_id": 5, "auction_id": 29873, "title": "1 oz Silver Round ", "winning_bid_amount": 20, "required_bid": 22.5,
           "starting_bid": 1, "end_time": "2026-12-29T00:00:00Z", "is_past_end_time": False} | lot
    return f"<p>10% on invoices under $10,000</p><p>{note}</p><script>window.__APOLLO_STATE__ = {json.dumps({'AuctionLot.5': raw})};</script>"


def test_bullock_open_lot():
    [found] = bullock.parse_lots(bullock_page())
    assert (found.lot_id, found.next_bid, found.premium_pct, found.shipping, found.ships) == ("b5", 22.5, 10, 0.0, True)
    assert bullock.parse_lots(bullock_page(), closed=True) == []


def test_free_shipping_from_fifteen_lots_up_is_not_free():
    [found] = bullock.parse_lots(bullock_page("FREE SHIPPING ON ALL INVOICES WITH 15 OR MORE LOTS!!"))
    assert found.shipping is None


@pytest.mark.parametrize("lot", [{"is_no_sale": True}, {"hide_winning_info": True}, {"has_reserve": True, "reserve_met": False}])
def test_a_bullock_lot_that_did_not_sell_is_no_evidence(lot):
    assert bullock.parse_lots(bullock_page(is_past_end_time=True, **lot), closed=True) == []


def test_an_evening_sale_belongs_to_the_day_it_closed_in_the_east():
    assert past.sale_day(sold(day="2026-12-23T01:30:00Z")) == "2026-12-22" and past.sale_day(sold()) == "2026-12-22"


def test_the_metal_price_never_comes_from_after_the_sale_or_long_before():
    assert past.metal_then(DAYS, "2026-12-18", "silver") == 44
    assert past.metal_then(DAYS, "2026-12-10", "silver") is None and past.metal_then(DAYS, "2026-12-30", "silver") is None


def test_a_past_sale_is_judged_at_that_days_metal_price():
    [sale] = past.sales([sold(day="2026-12-16")], lambda match: 40.0, DAYS, SPOT)
    assert (sale["value"], sale["share"], sale["kind"]) == (44.0, 1.0, "1 oz silver round")      # $44 paid, $44 back


def test_evidence_uses_the_real_shipping_or_the_same_guess_as_the_limits():
    sales = past.sales([sold(), sold(shipping=None)], lambda match: 100.0, DAYS, SPOT)
    found = buylist.evidence(sales, CFG)
    assert [ship for _, _, ship in found["past"]["1 oz silver round"]] == [0.0, buylist.shipping_guess(100, CFG)]
    assert found["past_sites"] == {"Matthew Bullock": 2} and found["past_days"] == ["2026-12-22", "2026-12-22"]


def test_look_alikes_and_maker_names_with_numbers():
    assert isinstance(identify(sold("2023 Fiji $1 American Silver Eagle Design 1/10 oz Fine Silver Coin")), Skip)
    bar = identify(sold("9 Fine Mint 5 oz .999 Fine Silver Ingot/ Bar"))
    assert isinstance(bar, Skip) or bar.units == 1


def test_worn_barber_coins_come_with_a_warning():
    found = identify(sold("Lot of (20) 90% Silver Barber Half Dollars"))
    assert isinstance(found, Match) and found.units == 10 and "worn thin" in found.confirm[0]
