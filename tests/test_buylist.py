import json
import shutil
import subprocess

import pytest

from broker import buylist, config
from broker.match import Match, Skip, count, identify
from broker.models import Lot
from databases import pure as buyers
from databases.kbid import closing_time, parse_list, parse_premium
from datetime import datetime, timezone

CFG = config.load(config.ROOT / "none.toml")
SPOT = {"gold": 3600.0, "silver": 42.0, "platinum": 1380.0}


def lot(title, description="", **more):
    return Lot(**{"source": "kbid", "lot_id": "1-2", "url": "https://www.k-bid.com/auction/1/item/2", "title": title,
                  "description": description, "premium_pct": 15, "next_bid": 10, "ships": True,
                  "end_time": "2027-01-05T23:10+00:00"} | more)


@pytest.mark.parametrize("title, description, metal, units, slug", [
    ("2014 $5 American Gold Eagle", "", "gold", 1, "110th-oz"),
    ("Nice lot of 100 assorted Old Winged-Head Silver Mercury Dimes", "", "silver", 10, "90-mixed"),
    ("40% Silver Kennedy Half Dollars (Lot of 20)", "", "silver", 10, "1-fv-40-silver-kennedy"),
    ("Set of 4 Morgan Silver Dollars 1881 & 1883 1884 Circulated US Coins", "", "silver", 4, "18781904-morgan"),
    ("Valcambi 5 Gram Platinum Bar", "", "platinum", 1, "5-gram-platinum"),
    ("PAMP 5 Gram Palladium Bar", "sealed in assay card", "palladium", 1, "5-gram-palladium"),
    ("100 oz. Fine Silver Royal Canadian Mint 2021 numbered Bar", "", "silver", 1, "100-oz-royal"),
    ("Superb BU 2001 $25 pure Platinum Eagle", "", "platinum", 1, "14-oz-american-Platinum")])
def test_a_clear_listing_becomes_one_buyer_product(title, description, metal, units, slug):
    found = identify(lot(title, description))
    assert isinstance(found, Match) and (found.metal, found.units) == (metal, units) and found.slug.startswith(slug)


@pytest.mark.parametrize("title", [
    "Gold Plated Replica Coins", "1 oz Copper Round", "U.S. Silver Roosevelt Dime Lot 90% Silver Mixed Dates",
    "Washington Silver Quarters", "Washington Quarters (Lot of 11)", "Morgan Dollar Album With Two Coins",
    "1967 One Dollar Silver Certificate", "Group of Holed Mercury Dimes 1943 1944", "1998-D Kennedy Half Dollar",
    "2023-P Silver Peace Dollar", "5 gram gold bar", "Group lot of 3 APMEX bars", "Gold tone necklace"])
def test_anything_unclear_is_set_aside_with_a_reason(title):
    found = identify(lot(title))
    assert isinstance(found, Skip) and found.why


def test_counting_does_not_mistake_sizes_or_dates_for_a_number_of_pieces():
    assert count("10 oz Silver Bar") == 1 and count("1922 Peace Dollar") == 1 and count("Pair of 1881-S Morgans") == 2
    assert count("Mercury Dimes") is None and count("1878 & 1878-S Morgan Silver Dollars") is None


def product(**bids):
    return {"title": "Buyer's product", "url": "https://www.collectpure.com/x",
            "bids": {name.replace("_", " "): {"price": price, "wanted": 5} for name, price in bids.items()}}


def test_a_graded_coin_never_gets_the_price_of_a_better_grade():
    graded = Match("x", "silver", 0.7734, 1, "Morgan", condition="MS63")
    bids = product(**{"MS62 (Mint State 62)": 69, "MS64 (Mint State 64)": 96})["bids"]
    assert buylist.offer(graded, bids)[1]["price"] == 69
    with pytest.raises(buyers.PriceError):
        buylist.offer(Match("x", "silver", 0.7734, 1, "Morgan", condition="MS60"), bids)


def test_a_loose_coin_gets_the_lowest_price():
    assert buylist.offer(Match("x", "silver", 0.7734, 1, "Morgan"), product(BU=60, Cull=30, AU=51)["bids"])[0] == "Cull"


@pytest.mark.parametrize("target", [0, 0.075, 0.25])
def test_the_limit_leaves_the_target_after_every_cost(target):
    bid = buylist.limit(390, 16, 15, 0.0, target)
    spent = buylist.cost(bid, 16, 15, 0.0)
    assert 390 - spent >= target * spent - 1e-9
    over = buylist.cost(bid + 0.02, 16, 15, 0.0)
    assert 390 - over < target * over


def test_a_lot_worth_less_than_its_shipping_has_no_limit():
    assert buylist.limit(3, 12, 15, 0, 0.075) == 0


def test_pickup_only_lots_are_left_out():
    lots = [lot("1922 Peace Dollar"), lot("1922 Peace Dollar", ships=False), lot("Washington Silver Quarters")]
    assert len(buylist.wanted(lots[1:])) == 0
    result = buylist.build(lots, {slug: product(Cull=30) for slug in buylist.wanted(lots)}, SPOT, CFG)
    assert len(result["rows"]) == 1 and result["skipped"]["Pickup only"] == 1


def test_too_few_wanted_is_said_out_loud():
    match = Match("x", "silver", 1, 8, "8 bars")
    assert "only for 5" in buylist.price(lot("x"), match, product(Any=42), SPOT, CFG)["notes"][0]


def test_the_page_opens_at_seven_and_a_half_percent_with_no_sales_tax():
    result = buylist.build([], {}, SPOT, CFG)
    assert result["target"] == 0.075 and result["tax"] == 0


def test_a_listing_cannot_break_out_of_the_page(tmp_path, monkeypatch):
    monkeypatch.setattr(buylist.config, "DATA", tmp_path)
    monkeypatch.setattr(buylist, "DATA", tmp_path / "a.json")
    monkeypatch.setattr(buylist, "PAGE", tmp_path / "a.html")
    page = buylist.write({"rows": [{"title": "</script><script>alert(1)</script>"}]}).read_text()
    assert "<script>alert(1)" not in page and "/*DATA*/null" not in page


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_and_the_code_agree_on_every_limit():
    page = buylist.TEMPLATE.read_text()
    formula = next(line for line in page.splitlines() if line.startswith("const limit="))
    rows = [{"net": 389.94, "shipping": 15.9, "premium": 15}, {"net": 4270.55, "shipping": 54.7, "premium": 12},
            {"net": 2.1, "shipping": 12, "premium": 0}]
    script = f"const D={{tax:0.02}};{formula}console.log(JSON.stringify({json.dumps(rows)}.flatMap(r=>[0,.075,.4].map(t=>limit(r,t)))))"
    shown = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert shown == [buylist.limit(r["net"], r["shipping"], r["premium"], 0.02, t) for r in rows for t in (0, .075, .4)]


def pure_page(price_in_view):
    data = ('{"orderbook_offer_live":[{"product_id":"other","variant_id":"%s","price":99900,"quantity":1,"active":true}]},'
            '{"id":"%s","title":"Cull"},{"orderbook_offer_live":[{"product_id":"main","variant_id":"%s","price":3004,'
            '"quantity":7,"active":true},{"product_id":"main","variant_id":"%s","price":5000,"quantity":7,"active":false}]}'
            ) % (("0" * 8 + "-0000-0000-0000-" + "0" * 12,) * 4)
    return (f"<h1>Morgan <b>Dollar</b></h1><p>Highest Bid</p><p>$<!-- -->{price_in_view}</p>"
            f"<script>self.__next_f.push({json.dumps([1, data])})</script>")


def test_buyer_prices_come_from_the_product_on_show_only():
    assert buyers.parse_product(pure_page("30.04")) == {"title": "Morgan Dollar", "bids": {"Cull": {"price": 30.04, "wanted": 7}}}


def test_a_price_that_does_not_match_the_page_is_refused():
    with pytest.raises(buyers.PriceError):
        buyers.parse_product(pure_page("31.00"))


def test_kbid_page():
    page = ('<h4 id="itemTitle1"><a href="/auction/68127/item/39"><strong>PAMP 5G Gold &amp; Bullion</strong></a></h4>'
            'Shipping Available <span id="lot_current_bid_1">$41.00</span><span id="lot_next_required_bid_1">$1,042.00</span>'
            ' Time Remaining: 1w 2d 3h No Connection! a fine bar Coins, Currency &amp; Precious Metals &gt; Coins')
    now = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
    [found] = parse_list(page, "Coins", now)
    assert (found.lot_id, found.title, found.current_bid, found.next_bid, found.ships) == (
        "68127-39", "PAMP 5G Gold & Bullion", 41.0, 1042.0, True)
    assert found.end_time == "2027-01-04T15:00+00:00" and found.description == "a fine bar"
    assert closing_time("", now) == "" and parse_premium("<b>Buyer's Premium Cap</b> 15.00% $1,500.00") == 15


def test_hidden_bids_fill_in_and_real_shipping_replaces_the_guess(monkeypatch):
    lots = [lot("1922 Peace Dollar", source="usauctionbrokers", lot_id="7", next_bid=None, starting_bid=1)]
    result = buylist.build(lots, {slug: product(Cull=30) for slug in buylist.wanted(lots)}, SPOT, CFG)
    monkeypatch.setattr(buylist.live_bids, "current_bids",
                        lambda ids: [{"lot_id": "7", "current_bid": 9.0, "shipping": 5.0}])
    assert "1 of 1" in buylist.add_hidden_bids(result)
    assert (result["rows"][0]["current"], result["rows"][0]["shipping"]) == (9.0, 5.0)


def test_an_expired_sign_in_leaves_the_list_as_it_was(monkeypatch):
    def refuse(ids):
        raise buylist.live_bids.BidError("Not signed in")
    monkeypatch.setattr(buylist.live_bids, "current_bids", refuse)
    result = {"rows": []}
    assert buylist.add_hidden_bids(result) == "Not signed in" and result == {"rows": []}
