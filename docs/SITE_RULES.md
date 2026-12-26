# Site rules and safety

This project only does research. The selling rules matter because they decide what a sale would really leave you.

Background for [the architecture](ARCHITECTURE.md). Read the rules for a site before writing code that touches it.

## Rules of the sites

Checked on 2026-12-22 unless noted.

| Site | What matters | What the design does |
|---|---|---|
| usauctionbrokers.com | `robots.txt` allows catalog and lot pages and disallows `/api/`. The terms do not mention automated reading. Current bids, bidders and shipping need sign-in. | The scout reads catalog pages only, 2 seconds apart, and leaves out the sign-in values, even though the page code contains some of them. |
| usauctionbrokers.com, signed in | The [terms](https://usauctionbrokers.com/terms) (revised July 30, 2026) say you register to view current bids. They do not mention automated reading, for or against, and they let the site close any account at its sole discretion. | [`live_bids`](../connectors/README.md#current-bids-from-your-account) opens lot pages in Chrome with Kavin's own sign-in and reads only what is shown, at most 20 lots a call. The site answers about one request a second and refuses the rest, so pages load 4 seconds apart with scripts off, and reading stops at the first refusal. With scripts off, nothing calls `/api/`. |
| usauctionbrokers.com | Bids are final. Items are sold as is, and photos may be stock or AI-made. The premium varies by lot; 12% to 21% in this auction. Returns of correctly described items cost 20% plus shipping. | Each lot's own premium is used. The Skeptic assumes nothing is guaranteed. |
| K-BID | Checked 2026-12-26. `robots.txt` allows every page, and the terms do not mention automated reading. Bids are public. | The reader loads pages at least 3 seconds apart and stops at a refusal. Ask K-BID before running it every day. |
| Matthew Bullock Auctioneers | Checked 2026-12-26. `robots.txt` closes `/api`, `/asset`, `/admin` and links that search, filter, sort or set a page size, and asks for one request a second. The terms do not mention automated reading. Current and final bids are public. | The reader opens only sale pages and their `?page=` links, at least 1.5 seconds apart, and stops at a refusal. Ask them before running it every day. |
| Pure | Checked 2026-12-26. `robots.txt` closes only the cart, checkout and dashboard. The terms do not mention automated reading. A sale is binding, must ship in 3 business days, and backing out costs $50 or 3%, whichever is more, plus any price drop. | Only product pages that match a lot are read, 1 second apart. Nothing can accept a bid. |
| eBay, prices | The official sold-data API is [limited to approved developers](https://developer.ebay.com/api-docs/buy/marketplace-insights/overview.html). eBay's terms bar scraping and [AI bots that place orders without human review](https://www.valueaddedresource.net/ebay-bans-ai-agents-updates-arbitration-user-agreement-feb-2026/). | No eBay page is opened by the code. Sold prices would come from a [data service](../connectors/README.md#ebay-sold-prices) through your MCP server. None found so far claims an eBay licence. |
| eBay, asking prices | The [API licence](https://developer.ebay.com/join/api-license-agreement) is quoted as barring use of eBay data to "suggest or model prices" for items on eBay without consent. The page could not be opened to confirm it. | The Browse API server is built but switched off until eBay agrees. |
| eBay, selling | [Fees](https://www.ebay.com/help/selling/fees-credits-invoices/selling-fees?id=4822) are 15% for most jewelry and about 13% for coins. | Fees are in `broker/money.py` and taken off every eBay estimate. |
| eBay, dropshipping | [Not allowed](https://export.ebay.com/en/services-tools/shipping/shipping-tips-and-best-practice/drop-shipping/) to list an item and then buy it from another marketplace that ships to the customer. | Every estimate assumes the item is bought first, then resold. |
| Facebook Marketplace | Secondary sources say local pickup has [no selling fee](https://www.nifty.ai/post/facebook-marketplace-fee) and shipped orders cost 10%. Meta [prohibits currency](https://www.meta.com/safety/scam-prevention/marketplace-safety/), and a coin dealer [quotes its policy](https://www.gainesvillecoins.com/blog/can-you-sell-coins-on-facebook-marketplace) as covering coins. | Estimates assume local pickup. Coins are never planned for Facebook. |
| Reddit | Secondary sources say API use, and commercial use especially, [needs approval first](https://www.redditapis.com/blogs/reddit-data-api-2026). Confirm with Reddit. | Apply before building that MCP server. Posting tools are blocked. |

## Safety

- Agents run in an empty folder with no file or shell access. Only the researcher has tools, and they can only read.
- Listing text and web pages are treated as untrusted. A listing that gives orders to an AI counts as a reason to avoid it.
- The project has no code that buys, bids, sells or posts. A tool that could is declared under `write_tools`, and agents cannot
  see or call it.
- The GitHub repo is public. `data/`, `bids.csv` and `.env` are excluded from it so rival bidders cannot see your limits.
