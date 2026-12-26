"""DATABASE: eBay, https://www.ebay.com, through its official Browse API
SWITCHED OFF. eBay's API licence may not allow its data to be used for pricing. Ask eBay's developer support first.

WHAT YOU GET    What sellers are asking for items that have NOT sold. It has no sold prices.
WHAT IT READS   https://api.ebay.com/buy/browse/v1/item_summary/search
KEY OR SIGN-IN  EBAY_CLIENT_ID and EBAY_CLIENT_SECRET in .env

RUN IT          python -m databases.ebay silver eagle
                It answers only that it is off. To turn it on after eBay agrees, remove `off=` from ABOUT below.

NOT TRIED YET   Written from its documentation and tested with made-up replies, because there is no key yet.
"""
from __future__ import annotations

import base64
import time

import httpx

from .common import TIMEOUT, About, ApiError, get_json, key, program

ABOUT = About("eBay", "https://www.ebay.com", "Asking prices of items that have not sold",
              keys=("EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET"),
              off="eBay's API licence may not allow this use. Ask its developer support first.")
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


def read(args) -> list[dict]:
    return ebay_listings(" ".join(args.words), args.limit)


if __name__ == "__main__":
    program(ABOUT, read)
