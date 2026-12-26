# Where to buy metals below value

Checked by Claude on December 26, 2026, so "I" below means Claude. The programs that read these sites are in [databases/](../databases/README.md), and the rules they follow are in [SITE_RULES.md](SITE_RULES.md).

This list covers gold, silver, platinum and palladium bars and coins from US sellers who ship. A script can read Matthew Bullock Auctioneers and K-BID to find lots, and Pure to know the resale price. Low bids early in a sale are not bargains yet. In Bullock's December 22 sale, I matched 264 lots to a Pure buyer, and none ended low enough to break even.

Metal prices used, per troy ounce: gold $3,637, silver $42.62, platinum $1,385, palladium $928 ([gold-api.com](https://api.gold-api.com/price/XAU)).

## Sources a script can read

These show prices without a sign-in, and their terms do not ban scripts. Best first. I took off GovDeals and GSA Auctions, because I found few or no bars and coins there and could not confirm that they ship.

| Source | Bars and coins there now | Added cost and shipping | How well a script can value it |
| --- | --- | --- | --- |
| [Matthew Bullock Auctioneers](https://www.bullockauctioneers.com/auctions), Illinois | About one bullion sale a week. The [December 28 sale](https://www.bullockauctioneers.com/auctions/29873-free-shipping-all-invoices-10-bp-monday-evening-bullion-auction-gold-silver-platinum-december-28th-2026) has 1,074 lots, 22 of them platinum, and ends from 7 PM Eastern. A 1,370-lot sale follows on January 3 | 10% premium on bullion sales under $10,000. Shipping is free on December 28 if you pay within 5 days | Very well. Bids and final prices are public. [bullock.py](../databases/bullock.py) reads them. [Terms](https://www.bullockauctioneers.com/terms-and-conditions) do not mention scripts |
| [K-BID](https://www.k-bid.com/items/category/Coins%252C%2BCurrency%2B%2526%2BPrecious%2BMetals%2B) | 83 lots of small gold and silver bars, rounds and eagles. No platinum or palladium bullion that I could find | 15% premium on the lots I opened. Six of the nine sales I checked clearly ship, such as [Agassiz](https://www.k-bid.com/auction/68144) for a flat $12 | Well. Its [crawler rules](https://www.k-bid.com/robots.txt) allow scripts. It refused a download tool's default name but answered one that named our script, so ask K-BID before running one daily. [kbid.py](../databases/kbid.py) reads it |
| [Pure](https://www.collectpure.com/order-sheet) | All four metals, sold between members | [No buyer fee; $25 shipping under $10,000](https://help.collectpure.com/en/articles/15697389-what-makes-pure-a-low-fee-marketplace-to-buy-and-sell-gold-and-silver) | Very well. Each product page gives the highest bid and how many the buyer wants. [pure.py](../databases/pure.py) reads it |
| [PropertyRoom](https://www.propertyroom.com/c/coins_precious-metal) | 136 precious metal lots, mostly from dealers. Its platinum and palladium section was empty | Premium on some lots. The lot I opened ships within the US | Fairly. Most prices I saw were well above metal value |

## Who buys platinum and palladium

These are Pure's highest bids on December 26, before its 1% seller fee. Platinum has steady demand. For palladium, stay with 1 oz bars, because buyers wanted only a few of the coins.

| Item | Highest bid | How many the buyers want |
| --- | --- | --- |
| 1 oz platinum eagle | $1,443 | 389 |
| 1 oz platinum maple leaf | $1,414 | 194 |
| 1 oz platinum bar, in sealed card | $1,409 | 113 |
| 1/10 oz platinum Britannia | $141 | 179 |
| 1 oz palladium bar | $951 | 244 |
| 1 oz palladium maple leaf | $1,062 | 5 |
| 1 oz palladium eagle | $1,337 | 2 |

**State unclaimed property sales** are worth watching for safe deposit box gold and silver. [Oregon](https://www.opb.org/article/2026/11/24/unclaimed-property-auction-oregon/), [Washington](https://dor.wa.gov/about/news-releases/2026/lost-treasures-bid-during-state-unclaimed-property-auction) and Maine held sales in 2026. I read about these in search results only and found no 2027 dates.

## Where bids end, compared with what buyers pay

These are final bids in Bullock's [December 22 sale](https://www.bullockauctioneers.com/auctions/29871-10-bp-tuesday-evening-bullion-auction-gold-silver-platinum-december-22nd-2026). The break-even bid is what you could pay, with the 10% premium and free shipping, and get your money back at Pure's highest bid on December 26. Gold and silver were slightly cheaper on December 22, so the comparison is fair or a little generous.

| Item | Lots sold | Lowest final bid | Middle final bid | Break-even bid |
| --- | --- | --- | --- | --- |
| 1 oz silver round or bar | 175 | $45.00 | $50.00 | $38.47 |
| 10 oz silver bar | 30 | $410.00 | $420.00 | $384.67 |
| 1 oz silver eagle, not graded | 6 | $55.00 | $71.25 | $40.90 |
| 1 gram gold bar | 40 | $115.00 | $140.00 | $109.71 |
| 1/10 oz gold eagle, not graded | 3 | $360.00 | $360.00 | $356.27 |
| 1 gram platinum bar | 10 | $47.50 | $47.50 | $40.77 |

- **The next sale looks cheap only because it is early.** On December 26, 1 gram platinum bars in the December 28 sale were at $10. The same bars ended at $47.50 or more last time.
- **Gold eagles came closest.** The 1/10 oz coins ended about $4 above break-even, so they are worth watching.
- **This is one auction house and one kind of buyer.** Pure pays close to metal value. Collectors may pay more, but I have not tested that. I have not checked final prices at AuctionNinja either.
- **K-BID looks the same.** The buy list later checked 1,548 finished lots on K-BID and Matthew Bullock. Only 15 closed low enough to make 7.5% selling to Pure.

## Before you bid

- **Shipping:** K-BID and CTBids mix lots that ship with lots that are pickup only, so check each sale's shipping terms.
- **Paying:** Bullock charges 3.5% extra for cards and nothing for bank transfer (ACH). Its transfers take 5 business days to clear, so ask first whether that still earns free shipping on December 28.
- **Sales tax:** many states don't tax investment bullion and coins, but the rules differ. A seller's checkout may still add tax, so check the invoice terms.
- **Dealer licence:** some states license people who buy precious metals to resell. Check the local rules before the first sale.

## Good places to buy, but only by hand

A sign-in would not fix any of these. These are the ones most worth browsing yourself, best first. The last column says why a script should not read them without written permission.

| Source | Bars and coins there now | Added cost | Why not a script |
| --- | --- | --- | --- |
| [Stack's Bowers precious metals auctions](https://auctions.stacksbowers.com/) | Weekly bars and coins, including platinum and palladium. The next is December 30 with 326 lots, according to search results. You bid a percentage of metal value | No buyer's premium. Shipping and handling are added, but I could not find the current rates | Refused my script, and its crawler rules shut out AI crawlers |
| [PeerMetals](https://peermetals.com/auctions) | All four metals, sold between members, with a page of items at or below metal value | Tracked shipping | [Terms](https://peermetals.com/terms) ban scripts. It does [offer tools](https://peermetals.com/help/topic/129) to an AI assistant inside your own Chrome or Edge, which can search but never bid or pay |
| [David Lawrence Rare Coins](https://www.davidlawrence.com/auctions) | Weekly coin auctions. I did not check for platinum or palladium | No buyer's premium. Shipping from $5. Takes bank wire and ACH | [Terms](https://www.davidlawrence.com/terms-and-conditions) ban robots and automated access |
| [AuctionNinja](https://www.auctionninja.com/) | One 190-lot sale has gold coins, silver and platinum eagles, and rolls of silver quarters. It ships | 18% premium, postage and a $5 fee in that sale | Terms ban copying its content, or using it for anything they do not expressly allow. They do not name scripts |
| [GreatCollections](https://www.greatcollections.com/Denomination/27/Platinum-Eagles) | Graded gold, silver and platinum eagles and older coins. The gold eagles I checked were already bid above metal value | [10% fee, or 12.5% by card](https://www.greatcollections.com/terms), $5 minimum | A notice on its pages bans copying or using its content in any way |
| [BidALot](https://auctions.bidalotcoinauction.com/) | About 320 small coin lots every Monday at 7 PM Eastern | 20% premium. Shipping from $10 | [Terms](https://auctions.bidalotcoinauction.com/terms-of-use/) allow personal use only and ban copying content |
| [US Marshals, run by Gaston & Sheehan](https://www.txauction.com/auctions) | No bars or coins in the first 48 lots of each of its three open sales. A federal sale there that ended December 1 had gold and silver eagles | 0% premium on the sale I opened, plus shipping | [Term 19](https://www.txauction.com/terms) bans robots, automated devices and manual copying |
| [CTBids](https://ctbids.com/) | Some silver dollars and dimes in estate sales. Look for lots marked shippable | 18% to 20% premium on the lots I saw | A notice on its pages bans reproducing them |

The sources below ban or block scripts. Saved-search email alerts are worth trying where a site offers them.

| Source | Why not a script |
| --- | --- |
| [HiBid](https://hibid.com/home/termsofuse) | Terms ban scraping and any automated access. It has many coin and bullion auctions |
| [ShopGoodwill](https://shopgoodwill.com/about/terms-of-use) | Terms ban robots, scripts and browser extensions it has not authorized |
| eBay | [Site rules](https://www.ebay.com/robots.txt) ban robots without permission. The [API licence](https://developer.ebay.com/join/api-license-agreement) also bars using its data to "suggest or model prices" for eBay items |
| [LiveAuctioneers](https://www.liveauctioneers.com/termsandconditions), [Invaluable](https://www.invaluable.com/robots.txt), [Everything But The House](https://www.ebth.com/terms) | Rules ban robots |
| [EstateSales.net](https://www.estatesales.net/terms-of-service), [Municibid](https://municibid.com/terms) | Terms ban automated collection or access |
| [Proxibid](https://www.proxibid.com/docs/ProxibidUUA.pdf) | Its agreement bans robots without written permission, according to a search summary |
| [Reddit](https://www.reddit.com/robots.txt), including r/Pmsforsale | Its crawler rules block all scripts |
| Craigslist, Facebook Marketplace | Secondary sources say both ban scraping |
| Heritage, MaxSold, GunBroker, Whatnot, Catawiki | Refused my script's request |

## Where you need to sign in

No source in the first table needs your sign-in for me to see prices, unlike usauctionbrokers.com. You need an account in these cases:

- **To bid or buy anywhere on the list.** K-BID also asks for a credit card on file to verify you.
- **To sell on Pure.** Its bids are public, but trading needs an account.
- **To see shipping and tax on Marshals lots.** Bidding there needs approval, which can take one business day. Payment is by wire, cashier's check, money order or cash within 4 business days.

[Bullion Price Check](https://bullionpricecheck.com/llms.txt) also needs no sign-in. It publishes dealer prices hourly, which shows when an auction bid is worse than buying from a shop. It asks for a paid key for commercial use, so check that before relying on it.
