"""DATABASE: PCGS, https://www.pcgs.com
The best-known coin grading company. It records what graded coins sold for and publishes a price guide.

WHAT YOU GET    For one exact coin and grade: past auction sales, then the guide price. The guide is what dealers ask for a
                coin PCGS has graded, so a loose coin is worth less.
WHAT IT READS   https://api.pcgs.com/publicapi, two calls for each coin
KEY OR SIGN-IN  PCGS_API_TOKEN in .env. It is free and allows 1,000 calls a day.

RUN IT          python -m databases.pcgs 7953 63
                The first number is the coin's PCGS number, the second its grade. Look the number up on pcgs.com/coinfacts.

NOT TRIED YET   Written from its documentation and tested with made-up replies, because there is no key yet.
"""
from __future__ import annotations

from datetime import date, timedelta

from .common import About, ApiError, get_json, key, program

ABOUT = About("PCGS", "https://www.pcgs.com", "Past sales and the guide price of one graded coin",
              ask="the coin's PCGS number and its grade, such as: 7953 63", keys=("PCGS_API_TOKEN",))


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


def read(args) -> list[dict]:
    if len(args.words) != 2 or not all(word.isdigit() for word in args.words):
        raise ApiError("Give the coin's PCGS number and its grade, such as: 7953 63")
    return coin_prices(args.words[0], int(args.words[1]), limit=args.limit)


if __name__ == "__main__":
    program(ABOUT, read)
