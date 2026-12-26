"""DATABASE: usauctionbrokers.com, the part that only members see, https://usauctionbrokers.com

WHAT YOU GET    The current bid and the shipping cost of the lots you name, up to 20 at a time.
WHAT IT READS   Each lot's own page, through your signed-in account. It only looks. It cannot press a button, so it cannot bid.
KEY OR SIGN-IN  Your sign-in, which the site ends after 24 hours. To sign in, run this and use the window that opens:
                    python -m broker.live_bids
                Your password is never seen or saved here, and the sign-in is kept outside this folder.

RUN IT          python -m databases.usauctionbrokers_bids 3981246
                The number is a lot number. Give several to read several. databases/usauctionbrokers.py shows them.

HOUSE RULES     See docs/SITE_RULES.md. Pages load 4 seconds apart, and the first refusal stops the reading.

The reading itself is in broker/live_bids.py.
"""
from __future__ import annotations

from broker import live_bids

from .common import About, ApiError, program

ABOUT = About("usauctionbrokers.com, member view", "https://usauctionbrokers.com",
              "The current bid and shipping of lots you name, through your own account",
              ask="lot numbers, such as: 3981246", sign_in="python -m broker.live_bids")


def read(args) -> list[dict]:
    try:
        rows = live_bids.current_bids(args.words)
    except live_bids.BidError as error:
        raise ApiError(str(error)) from error
    return [{"title": f"Lot {row['lot_id']}"} | row for row in rows]


if __name__ == "__main__":
    program(ABOUT, read)
