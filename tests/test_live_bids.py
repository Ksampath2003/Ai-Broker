"""The signed-in wording here is a guess from the signed-out page until a real signed-in page has been read."""
import pytest

from broker import connectors, live_bids

PAGE = ("<script>var hidden = 999</script><p>Lot # 123</p> Closing: Current Bid: <b>{bid}</b> {button} Lot Details "
        "Weighs 3 g. Shipping Information {shipping} Bidding Information Starting Bid: $1.00 High Bidder: x "
        "Buyer's Premium: 17% FEATURED LOTS Current Bid: $5.00")


def read(**parts):
    return live_bids.parse_lot(live_bids.visible(PAGE.format(**parts)), "123")


def test_reads_bid_and_shipping():
    assert read(bid="$1,201", button="PLACE BID", shipping="Estimated: $24.95") == {
        "lot_id": "123", "current_bid": 1201.0, "shipping": 24.95}


def test_no_bid_yet_is_not_the_starting_bid_or_another_lots_bid():
    assert read(bid="-", button="PLACE BID", shipping="Pickup only") == {
        "lot_id": "123", "current_bid": None, "shipping": None}


def test_signed_out_page_is_refused():
    with pytest.raises(live_bids.BidError, match="Not signed in"):
        read(bid="-", button="SIGN IN OR REGISTER TO BID", shipping="Sign in to see estimated shipping")


def test_broken_page_is_refused():
    with pytest.raises(live_bids.BidError, match="did not load"):
        live_bids.parse_lot("Too Many Requests", "123")


def test_sign_in_data_stays_outside_the_published_folder():
    assert not live_bids.PROFILE.is_relative_to(connectors.ROOT)


def test_bids_never_reach_the_price_researcher():
    access = connectors.for_researcher(connectors.load())
    assert not any("current_bids" in tool for tool in access.tools)
