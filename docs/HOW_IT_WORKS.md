# How Broker works today

This describes the code on December 26, 2026. [METAL_DESIGN.md](METAL_DESIGN.md) is the plan it is being built towards.

Broker finds gold, silver, platinum and palladium at US auctions and works out the most to bid on each lot. Buying and selling are only designed. Nothing in the code can place a bid, pay or sell.

- **Two paths work today.** The buy list uses plain code and follows the current plan: bars and coins that ship within the USA. The AI review uses three agents and last ran on December 22.
- **The AI review still follows the earlier plan.** It also looks at jewelry, and it prices items for eBay and Facebook Marketplace.
- **An agent answers price questions.** It runs the programs in [databases/](../databases/README.md) and gives current figures with links.
- **Six steps are planned.** They cover buying, checking and selling, with Kavin approving each purchase and each sale.

## The architecture today

![Broker's architecture on December 26, 2026. Twelve numbered steps and the Informer work today. Six steps for buying and selling are planned.](images/how-it-works.svg)

The two paths at the top share the Scout and the live bid check, but not their results. An AI verdict does not change the buy list, and the buy list does not use any AI.

## What each step does

The numbers match the picture. The file that does each step is in brackets. Run the commands from the project folder.

### Finding lots

**1. Scout** (`databases/usauctionbrokers.py`, `databases/kbid.py`, `databases/bullock.py`). Reads the title, description, premium and closing time of each open lot, and the current bid where the site shows it to everyone. It waits 2 to 3 seconds between pages, and a refusal stops it. For the AI review, `broker/screen.py` also ranks the usauctionbrokers.com lots, so the agents start with the ones whose metal is easiest to check.

### The buy list

Run `.venv/bin/python -m broker scan`, then `.venv/bin/python -m broker buylist`.

**2. Matcher** (`broker/match.py`). Uses fixed rules to work out the exact product, such as a 5 gram PAMP gold bar in its sealed card. If the metal, size, maker or count is unclear, it skips the lot instead of guessing. Pickup-only lots are dropped too.

**3. Exit pricer** (`databases/pure.py`). Opens that product on [Pure](https://www.collectpure.com/order-sheet), an online marketplace where buyers post live bids, and takes the highest one. A loose coin with no grade gets Pure's lowest condition price, whatever the listing says. Pure's selling fee then comes off: 0.75% for gold, 1% for the other metals and 1.5% for collectible coins.

**4. Buy rule** (`broker/buylist.py`). Works back from that cash to the highest bid that still leaves the profit target, which starts at 7.5%. It takes off the auction's premium and shipping. Sales tax comes from `config.toml`. If the site doesn't state shipping, it guesses $12 a lot plus 1%.

Here is the math with made-up round numbers:

| A gold bar | Amount |
| --- | --- |
| Highest bid on Pure | $600.00 |
| Cash after Pure's 0.75% fee | $595.50 |
| Most to spend in all and still make 7.5% | $553.95 |
| Less shipping, a guess of $12 plus 1% | $535.95 |
| Less a 15% premium = **highest bid** | **$466** |

**5. Past-sale check** (`broker/past.py`). Compares each limit with what similar lots finally sold for, because early bids nearly always look cheap. Each past sale is adjusted for the metal price on the day it closed. A lot counts as worth a bid only when there are at least five similar past sales and one in ten closed at or under its limit.

This matters more than any other step. On December 26, the check covered 1,548 finished lots on K-BID and Matthew Bullock. Only 15 had closed low enough to make 7.5%, and no open lot with a visible bid was worth bidding on.

### The AI review

Run `.venv/bin/python -m broker scan`, then `.venv/bin/python -m broker find`. The agents read and judge. Code does the math and checks their quotes and links.

**6. Identifier** (`broker/agents/identifier.py`). Reads the listing and records the metal, purity, weight, stones and brand. It must copy the words that state the purity and weight. If those words aren't in the listing, code deletes the number. Well-known coins and bars can use their official weight instead.

**7. Price researcher** (`broker/agents/researcher.py`). Looks for prices of similar items on the web and in the connected price tools. Code throws out any price whose link or amount never appeared in a search result. Real sale prices are its weak spot: the coin price tool still needs a key, and no source of eBay sold prices is connected.

**8. Skeptic** (`broker/agents/skeptic.py`). Looks for reasons not to buy. It throws out comparisons that aren't the same kind of item, lists the risks and sets how much to cut from the resale price. It can also stop a lot completely. It never sees the profit math.

**9. Decision** (`broker/money.py`). Works out what would be left after selling in three places, and takes the best one:

- **A gold or silver buyer:** 85% of the metal value, which is a guess
- **eBay:** the low end of similar sales, after fees and shipping
- **Facebook Marketplace:** 75% of the eBay price, which is also a guess. Coins are left out

It then works back to the highest bid that leaves at least 7.5% and $30. If the evidence is thin, the verdict is "not enough evidence."

### Live bids and results

**10. Live bid check** (`broker/live_bids.py`). usauctionbrokers.com shows bids only to members, so this step opens up to 20 lots through Kavin's own sign-in and reads the bid and shipping. It runs after the pricing, so a bid can't sway an estimate. The sign-in lasts 24 hours, and `.venv/bin/python -m broker.live_bids` renews it. Without it, those lots show a limit but no current bid. K-BID and Matthew Bullock show bids to everyone, so the Scout already has them.

**11. Buy list page** (`broker/buylist.html`). Shows each lot with the most to bid, every cost, what Pure pays and why. Moving the profit target on the page recalculates every limit. The finished page is saved as `data/buylist.html`, which stays on the computer that made it, so other bidders can't see the limits.

**12. Report and budget simulation** (`broker/report.py`, `broker/simulate.py`). The report shows the quotes, prices, risks and math behind each AI verdict. `.venv/bin/python -m broker simulate` then picks the lots with the most expected profit that fit a set budget. It spends nothing.

### Price questions

Run `.venv/bin/python -m broker ask "What is Pure paying for a Silver Eagle right now?"`.

**Informer** (`broker/agents/informer.py`). An AI agent picks the right programs in `databases/`, runs them, and answers with the figures, the time they were read and the links. Code removes any link the programs didn't return. It has no number in the picture because it stands apart from both paths: its answers don't change the buy list or the AI review.

### Buying and selling, planned

None of these steps has any code yet. They come from the [design for the metal agents](METAL_DESIGN.md).

| Step | Done by | What it would do |
| --- | --- | --- |
| 13. Ledger | Code | Counts cash, open bids and metal on hand, and blocks any purchase over a limit |
| 14. Buyer | AI agent | Rechecks the lot and Pure's bid shortly before closing, then writes a one-page buy card |
| 15. Kavin buys | Kavin | Approves the card, enters one maximum bid on the auction site and pays by bank wire |
| 16. Inspector | AI agent | Compares the weight, size and photos of what arrived with the listing, and drafts a return claim if they differ |
| 17. Seller | AI agent | Compares every place to sell on the day the metal arrives, and writes the packing steps |
| 18. Kavin sells | Kavin | Accepts the best offer and ships within 3 business days |

The main risk sits between steps 15 and 18. Kavin could own the metal for up to about three weeks, and Pure's price isn't locked until the sale. A 7.5% target covers a price drop of about 7%.

## Where the code differs from the design

- **The buy list has no AI.** The design has the Identifier and Skeptic check every lot before the Buy rule. Until they are connected, nothing looks for fakes on the buy list.
- **The Buy rule uses the profit target.** The design used a bigger cushion, based on how far metal prices fell in the past year.

[ARCHITECTURE.md](ARCHITECTURE.md) covers only the AI review, and lists what is left to complete in it.
