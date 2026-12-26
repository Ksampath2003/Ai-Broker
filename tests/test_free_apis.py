"""The APIs that need a key are tested against replies in the format their docs give, not against the live service."""
import asyncio

import httpx
import pytest

from broker import connectors, free_apis
from broker.agents.researcher import check_comps
from broker.models import Comp
from databases import ebay, pcgs
from databases.common import ApiError

ALL_KEYS = ("METALCHARTS_API_KEY", "RAPIDAPI_KEY", "PCGS_API_TOKEN", "EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET")
GOLD_API = {"XAU": 3600.0, "XAG": 41.0, "XPT": 1300.0}


@pytest.fixture
def web(monkeypatch):
    """Answers requests from a dict of {part of the address: reply}. Records what was asked."""
    for name in ALL_KEYS:
        monkeypatch.delenv(name, raising=False)
    replies, asked = {}, []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        for part, reply in replies.items():
            if part in str(request.url):
                return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
        if request.url.host == "api.gold-api.com":
            return httpx.Response(200, json={"price": GOLD_API[request.url.path.split("/")[-1]]})
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=True)
    monkeypatch.setattr(httpx, "get", lambda url, follow_redirects=True, **kw: client.get(url, **kw))
    monkeypatch.setattr(httpx, "post", client.post)
    return replies, asked


def metalcharts(gold, **extra):
    quote = {"currency": "USD", "unit": "toz", "stale": False, **extra}
    return {"success": True, "data": {"XAU": {"price": gold, **quote}, "XAG": {"price": 41.1, **quote},
                                      "XPT": {"price": 1301.0, **quote}}}


def test_metals_work_without_any_key(web):
    spot = free_apis.metal_spot()
    assert spot == {"usd_per_troy_ounce": {"gold": 3600.0, "silver": 41.0, "platinum": 1300.0},
                    "sources": ["gold-api.com"], "notes": []}


def test_a_feed_that_reads_too_high_cannot_raise_a_limit(web, monkeypatch):
    monkeypatch.setenv("METALCHARTS_API_KEY", "k")
    web[0]["metalcharts"] = metalcharts(7200.0)
    spot = free_apis.metal_spot()
    assert spot["usd_per_troy_ounce"]["gold"] == 3600.0 and "disagree on gold by 100%" in spot["notes"][0]
    assert web[1][0].headers["authorization"] == "Bearer k"


def test_metal_sentinel_is_only_a_backup(web, monkeypatch):
    monkeypatch.setenv("METALCHARTS_API_KEY", "k")
    monkeypatch.setenv("RAPIDAPI_KEY", "r")
    web[0]["metalcharts"] = metalcharts(3601.0)
    assert free_apis.metal_spot()["sources"] == ["MetalCharts", "gold-api.com"]
    web[0]["metalcharts"] = httpx.Response(429)
    for symbol, price in (("AU", 3599.0), ("AG", 40.9), ("PT", 1299.0)):
        web[0][f"symbol={symbol}"] = {"ID": 0, "results": [{"symbol": symbol, "mid": price, "unit": "OUNCE"}]}
    spot = free_apis.metal_spot()
    assert spot["sources"] == ["Metal Sentinel", "gold-api.com"] and spot["usd_per_troy_ounce"]["gold"] == 3599.0
    assert "free limit is used up" in spot["notes"][0]


@pytest.mark.parametrize("bad", [metalcharts(3600.0, stale=True), metalcharts(115.0, unit="g"), {"data": {}}])
def test_unusable_metal_quotes_are_skipped(web, monkeypatch, bad):
    monkeypatch.setenv("METALCHARTS_API_KEY", "k")
    web[0]["metalcharts"] = bad
    spot = free_apis.metal_spot()
    assert spot["sources"] == ["gold-api.com"] and "MetalCharts was not used" in spot["notes"][0]


COIN = {"IsValidRequest": True, "Name": "1929 $2.50", "Grade": "MS63", "PriceGuideValue": 700.0,
        "CoinFactsLink": "https://www.pcgs.com/coinfacts/coin/1"}


def test_coin_sales_are_sold_and_the_guide_is_only_asking(web, monkeypatch):
    monkeypatch.setenv("PCGS_API_TOKEN", "t")
    web[0]["GetCoinFactsByGrade"] = COIN
    web[0]["GetAPRByGrade"] = {"IsValidRequest": True, "Auctions": [
        {"Service": "PCGS", "Auctioneer": "House", "Price": 610.0, "Date": "10-01-2026", "AuctionLotUrl": "https://h/1"}]}
    rows = pcgs.coin_prices("1", 63)
    assert [(r["kind"], r["price_usd"]) for r in rows] == [("sold", 610.0), ("asking", 700.0)]
    assert web[1][0].headers["authorization"] == "bearer t"
    assert dict(web[1][0].url.params) == {"PCGSNo": "1", "GradeNo": "63", "PlusGrade": "false"}


def test_coin_guide_survives_missing_auction_data(web, monkeypatch):
    monkeypatch.setenv("PCGS_API_TOKEN", "t")
    web[0]["GetCoinFactsByGrade"] = COIN
    assert [r["kind"] for r in pcgs.coin_prices("1", 63)] == ["asking"]
    web[0]["GetCoinFactsByGrade"] = {"IsValidRequest": False, "ServerMessage": "No data found"}
    with pytest.raises(ApiError, match="No data found"):
        pcgs.coin_prices("1", 63)


def test_ebay_listings_are_asking_prices(web, monkeypatch):
    monkeypatch.setenv("EBAY_CLIENT_ID", "a")
    monkeypatch.setenv("EBAY_CLIENT_SECRET", "b")
    monkeypatch.setitem(ebay._token, "until", 0.0)
    web[0]["oauth2/token"] = {"access_token": "T", "expires_in": 7200}
    web[0]["item_summary/search"] = {"itemSummaries": [
        {"title": "Ring", "price": {"value": "99.50", "currency": "USD"}, "itemWebUrl": "https://www.ebay.com/itm/1?x=2"},
        {"title": "Ring", "price": {"value": "80", "currency": "EUR"}, "itemWebUrl": "https://www.ebay.com/itm/2"}]}
    rows = ebay.ebay_listings("ring")
    assert [(r["kind"], r["price_usd"], r["url"]) for r in rows] == [("asking", 99.5, "https://www.ebay.com/itm/1")]


def test_a_tool_without_its_key_is_left_out(monkeypatch):
    server = connectors.load()["free_apis"]
    monkeypatch.delenv("PCGS_API_TOKEN", raising=False)
    access = connectors.for_researcher({"free_apis": server})
    assert access.tools == ("mcp__free_apis__diamond_price",)
    assert set(access.blocked) == {"mcp__free_apis__coin_prices", "mcp__free_apis__metal_spot"}
    monkeypatch.setenv("PCGS_API_TOKEN", "t")
    access = connectors.for_researcher({"free_apis": server})
    assert "mcp__free_apis__coin_prices" in access.tools and access.blocked == ("mcp__free_apis__metal_spot",)
    assert access.config["mcpServers"]["free_apis"]["env"]["PCGS_API_TOKEN"] == "t"


def test_an_agent_cannot_turn_an_asking_price_into_a_sale():
    text = '[{"title": "x", "price_usd": 700.0, "kind": "asking", "url": "https://p/1", "date": null}]'
    comp = Comp(title="x", price_usd=700, kind="sold", url="https://p/1", same_item="exact", differences="")
    kept, _ = check_comps([comp], text)
    assert kept[0].kind == "asking"


def test_lab_grown_diamonds_get_no_natural_price():
    from mcp import Client, StdioServerParameters
    launch = connectors._launch(connectors.load()["free_apis"])

    async def ask():
        async with Client(StdioServerParameters(**launch)) as client:
            return await client.call_tool("diamond_price", {"carat": 1, "color": "G", "clarity": "VS2", "origin": "lab"})
    reply = asyncio.run(ask())
    assert reply.is_error and "Lab-grown" in reply.content[0].text
