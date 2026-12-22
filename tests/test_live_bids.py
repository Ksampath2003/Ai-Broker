"""The wording matches a real signed-in lot page read on 2026-12-22. The amounts are made up."""
import pytest

from broker import connectors, live_bids

PAGE = ("<script>var hidden = 999</script><p>Lot # 123</p> Closing: Current Bid: <b>{bid}</b> {button} Lot Details "
        "Weighs 3 g. Shipping Information {shipping} Bidding Information Starting Bid: $1.00 Bid Increment: $50.00 "
        "Bid Count: 9 High Bidder : x Buyer's Premium : 17% Featured Lots Current Bid: $5.00")


def read(**parts):
    return live_bids.parse_lot(live_bids.visible(PAGE.format(**parts)), "123")


def test_reads_bid_and_shipping():
    assert read(bid="$2,345.00", button="Bid Bid Count: 9 Bid Increment: $50.00", shipping="Estimated Shipping & Handling Fee : $24.95") == {
        "lot_id": "123", "current_bid": 2345.0, "shipping": 24.95}


def test_free_shipping_is_zero():
    assert read(bid="$80.00", button="Bid", shipping="Estimated Shipping & Handling Fee : Free Shipping!")["shipping"] == 0


def test_no_bid_yet_is_not_the_starting_bid_or_another_lots_bid():
    assert read(bid="-", button="Bid Bid Count: 0 Bid Increment: $50.00", shipping="Pickup only") == {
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
