import asyncio
import json

import pytest

from broker import config, connectors, report
from broker.agents.identifier import check_quotes
from broker.agents.researcher import check_comps
from broker.llm import read_stream
from broker.models import Case, Comp, Facts, Lot, Quote, Research, Skepticism
from broker.money import decide, ebay_fee, max_bid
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
    spent = d.max_bid * 1.21 * 1.07 + 40
    assert d.net_after_selling / spent >= 1.25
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


def test_report_shows_the_reasoning():
    c = case(comps=[comp(1300)])
    c.decision = decide(c, CFG)
    text = report.explain(c)
    assert '"20 grams"' in text and "Metal value" in text and "Highest sensible bid" in text
