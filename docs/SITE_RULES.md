# Site rules, safety and later phases

Background for [the architecture](ARCHITECTURE.md). Read the rules for a site before writing code that touches it.

## Rules of the sites

Checked on 2026-12-22 unless noted.

| Site | What matters | What the design does |
|---|---|---|
| usauctionbrokers.com | `robots.txt` allows catalog and lot pages and disallows `/api/`. The terms do not mention automated reading. Current bids, bidders and shipping need sign-in. | Reads catalog pages only, 2 seconds apart. Leaves out the sign-in values, even though the page code contains some of them. |
| usauctionbrokers.com | Bids are final. Items are sold as is, and photos may be stock or AI-made. The premium varies by lot; 12% to 21% in this auction. Returns of correctly described items cost 20% plus shipping. | You approve every bid. Each lot's own premium is used. The Skeptic assumes nothing is guaranteed. |
| eBay, prices | The official sold-data API is [limited to approved developers](https://developer.ebay.com/api-docs/buy/marketplace-insights/overview.html). eBay's terms bar scraping and [AI bots that place orders without human review](https://www.valueaddedresource.net/ebay-bans-ai-agents-updates-arbitration-user-agreement-feb-2026/). | No eBay page is opened by the code. Sold prices should come through your MCP server from a licensed provider. |
| eBay, asking prices | The [API licence](https://developer.ebay.com/join/api-license-agreement) is quoted as barring use of eBay data to "suggest or model prices" for items on eBay without consent. The page could not be opened to confirm it. | The Browse API server is built but switched off until eBay agrees. |
| eBay, selling | [Fees](https://www.ebay.com/help/selling/fees-credits-invoices/selling-fees?id=4822) are 15% for most jewelry and about 13% for coins. | Fees are in `broker/money.py`. Phase 3 should use eBay's official selling API with your account. |
| eBay, dropshipping | [Not allowed](https://export.ebay.com/en/services-tools/shipping/shipping-tips-and-best-practice/drop-shipping/) to list an item and then buy it from another marketplace that ships to the customer. | You list an item only after you own it. This is buying and reselling, not dropshipping. |
| Facebook Marketplace | I found no public posting API for individual sellers; the [item API](https://developers.facebook.com/docs/marketplace/partnerships/) is for partners. | Phase 3 prepares the photos, title and price, and you post it. |
| Reddit | Secondary sources say API use, and commercial use especially, [needs approval first](https://www.redditapis.com/blogs/reddit-data-api-2026). Confirm with Reddit. | Apply before building that MCP server. Posting tools are blocked in phase 1. |

## Safety

- Agents run in an empty folder with no file or shell access. Only the researcher has tools, and they can only read.
- Listing text and web pages are treated as untrusted. A listing that gives orders to an AI counts as a reason to avoid it.
- MCP tools that post or buy are declared as `write_tools`. Agents cannot see or call them.
- The GitHub repo is public. `data/`, `bids.csv` and `.env` are excluded from it so rival bidders cannot see your limits.

## Later phases, not started

1. **Buy:** you approve a lot, a bid is placed up to the limit, and the item is checked when it arrives.
2. **Sell:** an agent writes the listing, you approve it, and it goes on eBay. For Facebook Marketplace it prepares a
   draft that you post.
3. **Learn:** each real sale price goes back into `config.toml` to replace a guess.
