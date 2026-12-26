# Metal middleman: agent architecture

This is the design from December 26, 2026, not a list of what is built. [HOW_IT_WORKS.md](HOW_IT_WORKS.md) shows what the code does today. The budget is left out, because this repo is public.

The system bids on a US gold or silver bar or coin only when a buyer is already bidding for that exact product at a price that covers every cost. Agents find, check and prepare each trade. Kavin approves and pays for it.

- **The known buyer is [Pure](https://www.collectpure.com/order-sheet).** It shows live bids for each exact bar and coin without a sign-in, and takes 0.75% on most gold and 1% on silver.
- **It can't sell first and buy later.** A sale on Pure is binding and must [ship within 3 business days](https://www.collectpure.com/blog/selling-fees-and-shipping-costs-on-pure). usauctionbrokers.com can take [up to 10 business days](https://usauctionbrokers.com/terms) to ship a lot. So Kavin owns the metal for up to about three weeks, and the price can fall in that time.
- **Good lots will be rare.** A tenth-ounce Gold Eagle has to be won at about 73% of its metal value. The first stage tests how often that happens, without spending money.

**The first stage now runs as a simulation.** `python -m broker buylist` lists today's lots, the most to bid on each and why, using plain code and no AI agents.

## How a trade moves through it

![The design: find, value, buy, sell. Five AI agents, five code steps, and two steps only Kavin takes.](images/metal-design.svg)

A lot that fails any step is dropped, and the reason is saved. Most lots should stop at the Matcher or the Buy rule.

## What each part does

AI agents read and judge. Code does all the math, so the same facts always give the same bid limit.

| Part | Done by | Job | Hands on | Built on December 26? |
| --- | --- | --- | --- | --- |
| Scout | Code | Reads new lots, closing times, premium and shipping. Keeps only US lots that ship | Raw lots | Yes |
| Identifier | AI agent | Reads the text and photos. Names metal, purity, weight, maker and year, and quotes the listing for each | A described item | Only in the AI review |
| Matcher | Code | Finds the one Pure product that fits exactly. No match means no trade | A product with a live market | Yes |
| Exit pricer | Code | Reads the highest bid and how many are wanted, then takes off the selling fee | Cash a sale would bring today | Yes |
| Skeptic | AI agent | Looks for signs of fakes, stock photos, plated items and bad return terms | Pass or stop, with reasons | Only in the AI review |
| Buy rule | Code | Works back from that cash to the highest safe bid | One number, with its steps | Yes, with a 7.5% target instead |
| Ledger | Code | Counts cash, open bids and metal on hand. Blocks anything over a limit | Room to buy, or a stop | No |
| Buyer | AI agent | Rechecks the lot and the Pure bid shortly before closing. Writes the buy card | A card for Kavin to approve | No |
| Inspector | AI agent | Compares Kavin's weight, size and photos with the listing. Drafts a return claim if they differ | Pass or return | No |
| Seller | AI agent | Compares every place to sell on the day the metal arrives. Writes the packing steps | A card for Kavin to approve | No |

After each sale, the Ledger compares the real profit with the forecast, and the Buy rule's guesses are corrected.

For bars and coins, Pure's live bids replace the web search for resale prices. The guess that a buyer pays 85% of metal value stays only as a fallback.

## The buy rule

The highest bid is the one that still breaks even if the metal price drops before the sale. These two examples use Pure's live bids on December 26, 2026 and usauctionbrokers.com costs.

| Step | 1/10 oz Gold Eagle | 10 oz silver bar |
| --- | --- | --- |
| Highest bid on Pure | $394.86 | $425.41 |
| Cash after Pure's fee (0.75% gold, 1% silver) | $391.90 | $421.16 |
| Cash if the price drops first (8.4% gold, 17% silver) | $358.98 | $349.56 |
| Less shipping from the auction ($40, a guess) | $318.98 | $309.56 |
| Less 12% premium and 7% sales tax (tax is a guess) = **highest bid** | **$266** | **$258** |
| That bid as a share of metal value | 73% | 61% |
| Profit if the price doesn't move | $33 | $72 |
| Profit if the price drops as above | about $0 | about $0 |

- **Where the price drops come from:** over the past year, one in ten 15-trading-day stretches fell at least that much ([gold](https://finance.yahoo.com/quote/GC=F/), [silver](https://finance.yahoo.com/quote/SI=F/) futures). A worse fall would lose money. The worst was 17% for gold and 36% for silver.
- **Metal has been falling.** Since last December, gold is down 20% and silver 44%. That makes time in hand the biggest risk here, more than fees.
- **The simulation uses a 7.5% profit target instead**, with no $30 minimum. That breaks even if the price drops 7%, so it doesn't cover the drops above.

## Where it buys

The Scout reads usauctionbrokers.com, K-BID and Matthew Bullock Auctioneers. On the by-hand sites, Kavin finds a lot and enters its details, and the other steps run as usual. The [full source list](METAL_SOURCES.md) has the rest.

| Source | Can a script read it? | Cost on top of the bid | Watch for |
| --- | --- | --- | --- |
| [usauctionbrokers.com](https://usauctionbrokers.com/faq) | Yes. Live bids need a member's sign-in, which lasts 24 hours | 12% premium on the coin lots checked, tax, shipping | Auto Bid takes one maximum and bids up to it. Payment is due in 2 business days |
| [K-BID](https://www.k-bid.com/) | Yes, but ask K-BID before running it daily. Its rules don't forbid scripts, though it refuses some | 15% premium on the lots checked, tax | Pickup-only lots are left out: 22 of 588 on December 26 |
| [Matthew Bullock Auctioneers](https://www.bullockauctioneers.com/auctions) | Yes. Bids and final prices are public | 10% premium on bullion sales under $10,000. Shipping depends on the sale | In its December 22 sale, none of 264 lots matched to a Pure buyer closed low enough to break even |
| [AuctionNinja](https://www.auctionninja.com/) | By hand only. Its terms ban copying content | 18% premium in the sale checked, tax, postage, $5 fee | Each sale has its own seller and terms |
| [GreatCollections](https://www.greatcollections.com/terms) | By hand only. It bans using its content without written permission | 10% fee, $5 minimum | Collectors usually bid above metal value |
| [US Marshals auctions](https://www.txauction.com/terms) | By hand only. Term 19 forbids robots and automated devices | 0% premium, tax, shipping | No bars or coins found there now |

## Where it sells

Pure is the main place to sell, because its bids are visible before buying.

| Place | What is left after costs | Limits |
| --- | --- | --- |
| [Pure](https://help.collectpure.com/en/articles/8665420-selling-on-pure) | The bid less [0.75% to 1.5%](https://help.collectpure.com/en/articles/11900515-what-are-the-fees-for-selling-on-pure). Shipping label is free | Sellers must pass an identity check first. Pure tests every item. [Backing out](https://www.collectpure.com/terms) costs $50 or 3%, whichever is more, plus any price change |
| Local coin shop | Not measured. Ask two shops for a quote | The fallback if Pure rejects an item or its bids vanish |
| [eBay](https://www.ebay.com/help/selling/fees-credits-invoices/selling-fees?id=4822) | About 86% of the price, less shipping | The Gold Eagle would have to sell for about $471 to match Pure's $395 bid |
| [Amazon](https://sellercentral.amazon.com/help/hub/reference/external/G200164450) | Not usable at the start | Bars and rounds are banned. Legal-tender coins need Amazon's approval first |
| Facebook Marketplace | Not usable | Its rules are reported to ban coins |

## Money and safety limits

Agents never see a bank login, card or account number, and have no tool that can bid, pay or sell.

- **Separate bank account.** Keep only the trading money in it. Kavin sends each wire from there.
- **Spending cap.** Open bids count as spent, along with shipping, premium and tax.
- **Buy card.** It shows the lot, the matching Pure product, the highest bid, the worst case, the closing time and how to pay. It expires if Pure's bid falls or the lot changes.
- **Automatic stop.** No new buy cards after two losing trades in a row, or once total losses reach a set amount.
- **Records.** Every trade keeps its listing, photos, invoice and sale record, for taxes and for any dispute.
- **Dealer rules.** Federal [anti-money-laundering rules](https://www.law.cornell.edu/cfr/text/31/1027.100) start once a dealer both buys and sells more than $50,000 of metal in a year. The Ledger warns at $40,000. Some states also license metal dealers, so check the local rules before the first resale.

## Build order

Each stage has to pass before the next one starts, and no money moves until stage 3.

1. **Value.** Build the Matcher, Exit pricer and new Buy rule for usauctionbrokers.com. Done when 20 bar and coin lots, checked by hand, get the right product and limit.
2. **Paper trading.** For four weeks, record the closing price of every bar and coin lot next to its limit. Move on only if at least three lots closed under their limit.
3. **One real trade.** Kavin buys one small coin and sells it on Pure. Compare every real cost with the forecast.
4. **The full loop.** Add the Ledger, Buyer, Inspector and Seller, and run ten trades with Kavin approving each one.
5. **More sources, then more autonomy.** Decide both from the ten real results.

If stage 2 finds fewer than three lots, the sources are the problem, not the agents. Add another source and repeat it before spending anything.

## Decisions

- **How much can the agents do alone?** Recommended: Kavin approves every buy and every sale for the first ten trades. Bids and Pure sales are binding, so a mistake can't be undone.
- **Profit rule:** a 7.5% target, which can be changed on the buy list page.
