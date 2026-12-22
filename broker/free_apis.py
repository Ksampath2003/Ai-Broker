"""Clients for the free price APIs.

Used by the MCP servers in connectors/servers/ and by the metal math. Keys come from .env. Every function raises
ApiError with a plain reason when it has nothing to give, so nobody mistakes a failure for "worth nothing".
"""
from __future__ import annotations

import base64
import os
import time
from datetime import date, timedelta

import httpx
from mcp import Client

TIMEOUT = 20
METALS = {"gold": ("XAU", "AU"), "silver": ("XAG", "AG"), "platinum": ("XPT", "PT")}


class ApiError(RuntimeError):
    pass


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


# ---- Metals: MetalCharts, Metal Sentinel as its backup, and gold-api.com, which needs no key ----------------

def metalcharts() -> dict[str, float]:
    data = get_json("https://api.metalcharts.org/v1/prices",
                    headers={"Authorization": f"Bearer {key('METALCHARTS_API_KEY')}"}).get("data", {})
    prices = {}
    for metal, (symbol, _) in METALS.items():
        quote = data.get(symbol) or {}
        if quote.get("stale") or quote.get("currency", "USD") != "USD" or quote.get("unit", "toz") != "toz":
            raise ApiError(f"MetalCharts gave an old {metal} price or one in an unexpected unit")
        prices[metal] = quote.get("price")
    return prices


def metal_sentinel() -> dict[str, float]:
    host = "metal-sentinel.p.rapidapi.com"
    headers = {"X-RapidAPI-Key": key("RAPIDAPI_KEY"), "X-RapidAPI-Host": host}
    prices = {}
    for metal, (_, symbol) in METALS.items():
        reply = get_json(f"https://{host}/api/metal-quote", headers=headers,
                         params={"symbol": symbol, "currency": "USD"})
        quote = (reply.get("results") or [{}])[0]     # errors arrive as HTTP 200 without results
        if quote.get("unit") != "OUNCE":
            raise ApiError(f"Metal Sentinel gave no {metal} price per ounce")
        prices[metal] = quote.get("mid")
    return prices


def gold_api() -> dict[str, float]:
    return {metal: get_json(f"https://api.gold-api.com/price/{symbol}").get("price")
            for metal, (symbol, _) in METALS.items()}


def metal_spot() -> dict:
    """US dollars per troy ounce. Takes the lowest answer, so one bad feed cannot push a bid limit up."""
    answers: dict[str, dict[str, float]] = {}
    notes: list[str] = []

    def attempt(name: str, feed) -> None:
        try:
            prices = {metal: float(price or 0) for metal, price in feed().items()}
            if min(prices.values()) <= 0:
                raise ApiError(f"{name} left out a price")
            answers[name] = prices
        except ApiError as error:
            notes.append(f"{name} was not used: {error}.")

    if os.environ.get("METALCHARTS_API_KEY"):
        attempt("MetalCharts", metalcharts)
    if not answers and os.environ.get("RAPIDAPI_KEY"):
        attempt("Metal Sentinel", metal_sentinel)
    attempt("gold-api.com", gold_api)
    if not answers:
        raise ApiError("No metal price feed answered. " + " ".join(notes))
    lowest = {metal: min(prices[metal] for prices in answers.values()) for metal in METALS}
    for metal, low in lowest.items():
        gap = max(prices[metal] for prices in answers.values()) / low - 1
        if gap > 0.02:
            notes.append(f"The feeds disagree on {metal} by {gap:.0%}; the lower price was used.")
    return {"usd_per_troy_ounce": lowest, "sources": list(answers), "notes": notes}


# ---- Coins: PCGS -------------------------------------------------------------------------------------------

def coin_prices(pcgs_no: str, grade: int, plus_grade: bool = False, limit: int = 8) -> list[dict]:
    """Past auction sales first, then the PCGS guide price."""
    def pcgs(method: str, **extra) -> dict:
        reply = get_json(f"https://api.pcgs.com/publicapi/coindetail/{method}",
                         headers={"Authorization": f"bearer {key('PCGS_API_TOKEN')}"},
                         params={"PCGSNo": pcgs_no, "GradeNo": grade, "PlusGrade": str(plus_grade).lower(), **extra})
        if not reply.get("IsValidRequest"):
            raise ApiError(f"PCGS: {reply.get('ServerMessage') or 'no data'}")
        return reply

    coin = pcgs("GetCoinFactsByGrade")
    name = f"{coin.get('Name')} {coin.get('Grade') or grade}"
    page = coin.get("CoinFactsLink") or f"https://www.pcgs.com/coinfacts/coin/{pcgs_no}"
    rows = []
    try:
        since = (date.today() - timedelta(days=730)).strftime("%m-%d-%Y")
        sales = pcgs("GetAPRByGrade", StartDate=since, NumberOfRecords=limit).get("Auctions") or []
    except ApiError:
        sales = []        # the guide price is still useful without them
    for sale in sales[:limit]:
        if sale.get("Price"):
            rows.append({"title": f"{name}, graded by {sale.get('Service') or 'unknown'}, sold by {sale.get('Auctioneer')}",
                         "price_usd": float(sale["Price"]), "kind": "sold", "url": sale.get("AuctionLotUrl") or page,
                         "date": sale.get("Date"), "condition": f"graded {coin.get('Grade') or grade}"})
    if coin.get("PriceGuideValue"):
        rows.append({"title": f"{name}, PCGS guide: average dealer asking price for a PCGS-graded coin",
                     "price_usd": float(coin["PriceGuideValue"]), "kind": "asking", "url": page,
                     "date": str(date.today()), "condition": f"PCGS graded {coin.get('Grade') or grade}"})
    return rows


# ---- Diamonds: OpenFacet -----------------------------------------------------------------------------------

async def diamond_price(carat: float, color: str, clarity: str, shape: str = "round", stones: int = 1) -> dict:
    """Online retail benchmark for natural, GIA-graded diamonds."""
    # Their server breaks its own output schema for round stones, so strict checking of the reply is off.
    try:
        async with Client("https://mcp.openfacet.net/", validate_tool_results=False,
                          read_timeout_seconds=TIMEOUT) as client:
            reply = await client.call_tool("get_diamond_price", {
                "carat": carat, "color": color.upper(), "clarity": clarity.upper(), "shape": shape.lower()})
    except Exception as error:      # the client raises grouped errors when the site is down
        raise ApiError(f"could not reach OpenFacet: {type(error).__name__}") from error
    quote = reply.structured_content or {}
    if reply.is_error or not quote.get("total_usd"):
        raise ApiError("OpenFacet: " + (" ".join(getattr(c, "text", "") for c in reply.content) or "no price"))
    each = f"{quote['carat']} ct {quote['shape']} {quote['color']} {quote['clarity']}"
    return {"title": f"{stones} x {each}" if stones > 1 else each, "price_usd": float(quote["total_usd"] * stones),
            "kind": "retail", "url": quote["tracking_url"], "date": str(date.today()), "condition": "new"}


# ---- eBay listings that are still for sale: Browse API ------------------------------------------------------

_token = {"value": "", "until": 0.0}


def ebay_token() -> str:
    if time.time() > _token["until"]:
        login = base64.b64encode(f"{key('EBAY_CLIENT_ID')}:{key('EBAY_CLIENT_SECRET')}".encode()).decode()
        try:
            reply = httpx.post("https://api.ebay.com/identity/v1/oauth2/token", timeout=TIMEOUT,
                               headers={"Authorization": f"Basic {login}"},
                               data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"})
        except httpx.HTTPError as error:
            raise ApiError(f"could not reach eBay: {type(error).__name__}") from error
        if reply.status_code != 200:
            raise ApiError(f"eBay refused the sign-in ({reply.status_code}). Check that the keys are production keys.")
        body = reply.json()
        _token.update(value=body["access_token"], until=time.time() + body["expires_in"] - 60)
    return _token["value"]


def ebay_listings(query: str, limit: int = 10) -> list[dict]:
    reply = get_json("https://api.ebay.com/buy/browse/v1/item_summary/search",
                     headers={"Authorization": f"Bearer {ebay_token()}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
                     params={"q": query, "limit": limit, "filter": "buyingOptions:{FIXED_PRICE}"})
    return [{"title": item["title"], "price_usd": float(item["price"]["value"]), "kind": "asking",
             "url": item["itemWebUrl"].split("?")[0], "condition": item.get("condition")}
            for item in reply.get("itemSummaries", []) if item.get("price", {}).get("currency") == "USD"]
