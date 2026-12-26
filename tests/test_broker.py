import asyncio
import json

import pytest

from broker import config, connectors, pipeline, report, simulate
from broker.agents.identifier import check_quotes
from broker.agents.researcher import check_comps
from broker.llm import read_stream
from broker.models import Case, Comp, Facts, Lot, Quote, Research, Skepticism
from broker.money import decide, ebay_fee, max_bid
from broker.screen import in_focus, rough_metal_value, shortlist
from broker.sources.usauctionbrokers import parse_lots

CFG = config.load()
SPOT = {"gold": 3600.0, "silver": 41.0, "platinum": 1300.0}


def lot(**kw):
    return Lot(**{"source": "t", "lot_id": "1", "url": "https://x/1", "title": "14K gold chain",
                  "description": "Solid 14K gold. Weight 20 grams.", "premium_pct": 21, "starting_bid": 1, **kw})


def facts(**kw):
    return Facts(**{"kind": "metal_jewelry", "what_it_is": "A chain", "metal": "gold", "solid_metal": True,
                    "purity": 0.583, "weight_g": 20, "weight_basis": "stated", "weight_mostly_metal": True,
                    "stone_carats": None, "stone_origin": "none", "red_flags": [], "missing": [], "search_query": "x",
                    "quotes": [Quote(field="purity", quote="14K gold"), Quote(field="weight_g", quote="20 grams")], **kw})


def skeptic(**kw):
    return Skepticism(**{"comp_verdicts": [], "risks": [], "haircut": 0, "haircut_reason": "none",
                         "trust_metal_value": True, "fatal": False, **kw})


def comp(price, kind="sold", same="exact", url="https://e/1"):
    return Comp(title="c", price_usd=price, kind=kind, url=url, same_item=same, differences="")


def case(l=None, f=None, comps=(), s=None):
    return Case(lot=l or lot(), facts=f or facts(), research=Research(comps=list(comps), notes=""),
                skeptic=s or skeptic(), spot=SPOT)


def test_max_bid_really_leaves_the_target_profit():
    d = decide(case(), CFG)
    assert d.verdict == "UNDERVALUED_BELOW" and d.route == "metal"
    spent = d.max_bid * 1.21 * (1 + CFG["costs"]["purchase_tax_rate"]) + 40
    assert d.net_after_selling / spent >= 1 + CFG["target"]["min_roi"]
    assert d.net_after_selling / ((d.max_bid + 2) * 1.21 * 1.07 + 40) < 1.25


def test_current_bid_changes_the_verdict():
    limit = decide(case(), CFG).max_bid
    assert decide(case(lot(current_bid=limit - 50)), CFG).verdict == "UNDERVALUED"
    assert decide(case(lot(current_bid=limit)), CFG).verdict == "FAIR_OR_OVERPRICED"


@pytest.mark.parametrize("change", [{"solid_metal": False}, {"weight_g": None}, {"weight_mostly_metal": False}])
def test_no_metal_value_without_solid_weighed_metal(change):
    assert decide(case(f=facts(**change)), CFG).verdict == "NOT_ENOUGH_EVIDENCE"


def test_skeptic_can_stop_a_purchase_and_reject_comps():
    assert decide(case(s=skeptic(fatal=True)), CFG).verdict == "AVOID"
    none = facts(metal="none", purity=None, weight_g=None)
    bad = skeptic(comp_verdicts=[{"index": 0, "keep": False, "reason": "plated"}])
    assert decide(case(f=none, comps=[comp(900)], s=bad), CFG).verdict == "NOT_ENOUGH_EVIDENCE"
    assert decide(case(f=none, comps=[comp(900)]), CFG).max_bid > 0


def test_metal_floor_is_not_called_overpriced_when_stones_are_unpriced():
    stones = facts(kind="gemstone_jewelry", stone_origin="natural", stone_carats=17)
    d = decide(case(lot(starting_bid=5000), stones), CFG)
    assert d.verdict == "NOT_ENOUGH_EVIDENCE" and d.metal_only
    assert decide(case(lot(starting_bid=5000)), CFG).verdict == "FAIR_OR_OVERPRICED"
    assert "metal only" in report.headline(Case(lot=lot(), decision=decide(case(f=stones), CFG)))


def test_loose_comps_never_set_a_price():
    none = facts(metal="none", purity=None, weight_g=None)
    assert decide(case(f=none, comps=[comp(900, same="loose")] * 3), CFG).resale_price is None


def test_invented_quotes_and_the_facts_on_them_are_dropped():
    f = facts(weight_g=500, quotes=[Quote(field="purity", quote="14k GOLD"), Quote(field="weight_g", quote="500 grams")])
    dropped = check_quotes(f, lot())
    assert f.weight_g is None and f.purity == 0.583 and len(dropped) == 2


def test_invented_links_and_prices_are_dropped():
    text = 'Links: https://e/1 sold for $1,250.00 and https://e/2 for $99.95'
    kept, dropped = check_comps([comp(1250), comp(99.95, url="https://e/2"), comp(777), comp(99.95, url="https://no/1")], text)
    assert [c.price_usd for c in kept] == [1250, 99.95] and len(dropped) == 2


def test_prices_match_however_the_tool_writes_them():
    rows = '[{"price_usd": 48.5, "url": "https://e/1"}, {"price_usd": 41.0, "url": "https://e/2"}]'
    kept, _ = check_comps([comp(48.50), comp(41, url="https://e/2")], rows)
    assert len(kept) == 2


def test_status_events_do_not_break_the_reader():
    events = [{"type": "system", "message": "a plain text status"},
              {"type": "assistant", "message": {"content": [
                  {"type": "tool_use", "name": "StructuredOutput", "input": {"comps": [], "notes": "none"}}]}},
              {"type": "result", "is_error": False}]
    reply = read_stream("\n".join(map(json.dumps, events)), "", Research)
    assert reply.value.notes == "none"


def test_ebay_fees():
    assert ebay_fee(100, "metal_jewelry", 0) == pytest.approx(15.40)
    assert ebay_fee(2000, "watch", 0) == pytest.approx(150 + 65 + 0.40)
    assert ebay_fee(100, "coin_bullion", 0) == pytest.approx(13.65)
    assert max_bid(10, 21, 40, CFG) == 0


def test_scraper_leaves_out_what_the_site_hides_from_guests():
    state = {"Auction.9": {"category": [{"category_id": "2", "path_name": "Jewelry\\Rings"}]},
             "AuctionLot.5": {"auction_lot_id": "5", "auction_id": "9", "title": "Ring", "description_plain": "A ring",
                              "category_id": "2", "premium": {"type": "fixed", "amount": 19, "is_flat": False},
                              "starting_bid": 1, "end_time": "2026-12-25", "winning_bid_amount": 4321,
                              "winning_bidder": {"user_display": "someone"}, "required_bid": 4331}}
    [found] = parse_lots(f"<script> window.__APOLLO_STATE__ = {json.dumps(state)};</script>")
    assert found.premium_pct == 19 and found.category == "Jewelry > Rings"
    dumped = found.model_dump_json()
    assert found.current_bid is None and "4321" not in dumped and "someone" not in dumped


def test_example_connector_meets_the_contract():
    server = connectors.tomllib.loads(connectors.FILE.read_text())["servers"]["example_prices"]
    assert asyncio.run(connectors.check("example_prices", server)) == []


def test_write_tools_never_reach_an_agent():
    server = {"command": "python", "args": [], "read_tools": ["search_posts"], "write_tools": ["create_post"]}
    access = connectors.for_researcher({"reddit": server})
    assert access.tools == ("mcp__reddit__search_posts",) and access.blocked == ("mcp__reddit__create_post",)


def reviewed(lot_id, weight, **kw):
    c = case(lot(lot_id=lot_id, **kw), facts(weight_g=weight))
    c.decision = decide(c, CFG)
    return c


def test_simulation_stays_under_budget_and_explains_every_lot():
    cases = [reviewed("a", 9), reviewed("b", 7), reviewed("c", 5), reviewed("big", 200), reviewed("none", None)]
    chosen, passed = simulate.plan(cases, 1200, CFG)
    assert chosen and sum(p.cost for p in chosen) < 1200 and all(p.profit >= 30 for p in chosen)
    assert len(chosen) + len(passed) == len(cases)
    assert "Too big for the budget" in dict((c.lot.lot_id, why) for c, why in passed)["big"]
    text = simulate.write(chosen, passed, 1200, "", CFG)
    assert "Metal value" in text and "No money was spent" in text


def test_every_place_to_sell_is_compared():
    d = decide(case(comps=[comp(3000)]), CFG)
    assert set(d.options) == {"metal", "ebay", "facebook"} and d.route == "ebay"
    assert d.options["facebook"] == pytest.approx(3000 * CFG["pricing"]["local_factor"])
    assert decide(case(), CFG).options.keys() == {"metal"}


def test_coins_are_never_planned_for_facebook():
    coin = facts(kind="coin_bullion")
    assert "facebook" not in decide(case(f=coin, comps=[comp(3000)]), CFG).options


def test_silver_coins_are_found_when_the_listing_never_says_silver():
    def coin(lot_id, text):
        return Lot(source="t", lot_id=lot_id, url="u", title=text, description="", category="Coins > Other")
    lots = [coin("big", "Quarter dollar big coin, 155.5 grams"), coin("dimes", "12 Mercury Dimes"),
            coin("small", "Quarter dollar, 5.7 grams"), coin("nickels", "200 Buffalo Nickels")]
    assert [x.lot_id for x in lots if in_focus(x, SPOT)] == ["big", "dimes"]
    assert rough_metal_value(lots[0], SPOT) == pytest.approx(155.5 / 31.1035 * 0.999 * SPOT["silver"])


def test_standard_coins_are_valued_without_a_stated_weight():
    def value(text):
        return rough_metal_value(Lot(source="t", lot_id="1", url="u", title=text, description="", category="Coins > Other"), SPOT)
    assert value("$10 Total Face Value of 90% SILVER coinage") == pytest.approx(7.15 * SPOT["silver"])
    assert value("1989 commemorative set, Silver Dollar and $5 Gold Piece") == pytest.approx(
        0.2419 * SPOT["gold"] + 0.7734 * SPOT["silver"])
    assert value("1909 $5 Gold Indian") == 0


def test_plain_gold_stays_in_focus_when_ebay_pays_more():
    c = case(f=facts(weight_g=7), comps=[comp(700)])
    c.decision = decide(c, CFG)
    assert c.decision.route == "ebay" and simulate.in_focus(c)


def test_live_bids_and_shipping_redo_the_math(monkeypatch):
    cases = [reviewed("low", 9), reviewed("high", 9), reviewed("none", None)]
    asked = []
    def bids(ids):
        asked.extend(ids)
        return [{"lot_id": i, "current_bid": 100.0 if i == "low" else 9000.0, "shipping": 0.0, "checked_at": "now"} for i in ids]
    monkeypatch.setattr(pipeline.live_bids, "current_bids", bids)
    before = cases[0].decision.max_bid
    pipeline.add_live_bids(cases, CFG)
    assert asked == ["low", "high"] and cases[0].decision.max_bid > before      # free shipping raises the limit
    [pick], passed = simulate.plan(cases, 1200, CFG)
    assert pick.case.lot.lot_id == "low" and "current bid of $9,000" in dict((c.lot.lot_id, w) for c, w in passed)["high"]


def test_unread_bids_are_never_called_a_buy(monkeypatch):
    def signed_out(ids):
        raise pipeline.live_bids.BidError("Not signed in")
    monkeypatch.setattr(pipeline.live_bids, "current_bids", signed_out)
    cases = [reviewed("a", 9)]
    note = pipeline.add_live_bids(cases, CFG)
    text = simulate.write(*simulate.plan(cases, 1200, CFG), 1200, note, CFG)
    assert "Not signed in" in text and "Would buy" not in text


def test_bids_read_before_a_failure_are_kept(monkeypatch):
    def half(ids):
        return [{"lot_id": "a", "current_bid": 100.0, "shipping": 0.0, "checked_at": "now", "error": None},
                {"lot_id": "b", "current_bid": None, "shipping": None, "checked_at": None, "error": "Too Many Requests"}]
    monkeypatch.setattr(pipeline.live_bids, "current_bids", half)
    cases = [reviewed("a", 9), reviewed("b", 9)]
    note = pipeline.add_live_bids(cases, CFG)
    assert cases[0].lot.current_bid == 100 and cases[1].lot.current_bid is None and "Too Many Requests" in note


def test_simulation_leaves_out_lots_outside_the_focus():
    c = case(f=facts(kind="art", metal="none", purity=None, weight_g=None), comps=[comp(400)])
    c.decision = decide(c, CFG)
    chosen, [(_, why)] = simulate.plan([c], 1200, CFG)
    assert not chosen and "Outside the current focus" in why


def test_focus_keeps_metal_and_bullion_and_puts_plain_metal_first():
    lots = [lot(lot_id="stones", description="14K gold, 20 grams, diamond accents"), lot(lot_id="plain"),
            lot(lot_id="art", title="Signed print", description="Framed", category="Art"),
            lot(lot_id="coin", title="$5 American Gold Eagle", description="BU", category="Coins > Gold"),
            lot(lot_id="nickel", title="Buffalo nickels", description="Assorted", category="Coins")]
    assert [x.lot_id for x in shortlist(lots, SPOT, 9, focused=True)] == ["plain", "stones", "coin"]
    assert [x.lot_id for x in shortlist(lots, SPOT, 9, focused=True, max_metal=1000)] == ["coin"]


def test_private_numbers_override_the_public_ones(tmp_path):
    file = tmp_path / "private.toml"
    file.write_text("[simulation]\nbudget = 7\n[target]\nmin_profit = 99\n")
    cfg = config.load(file)
    assert cfg["simulation"]["budget"] == 7 and cfg["target"]["min_profit"] == 99 and cfg["target"]["min_roi"] == 0.075


def test_report_shows_the_reasoning():
    c = case(comps=[comp(1300)])
    c.decision = decide(c, CFG)
    text = report.explain(c)
    assert '"20 grams"' in text and "Metal value" in text and "Highest sensible bid" in text
