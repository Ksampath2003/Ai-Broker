# Architecture

## The whole system

```mermaid
flowchart TD
    subgraph P1["Phase 1: find and judge (built)"]
        A[Auction site] --> B["Scout (code)<br/>downloads and ranks lots"]
        B --> C["Identifier (agent)<br/>what is it, with quotes"]
        C --> D["Price researcher (agent)<br/>what does it sell for"]
        M["Free API server<br/>coins, diamonds"] --> D
        Y["Your MCP servers<br/>sold prices, Reddit, scrapers"] -.-> D
        S["Metal prices<br/>up to two feeds, lower one used"] --> F
        W[Web search] --> D
        D --> E["Skeptic (agent)<br/>why might this be a mistake"]
        E --> F["Decision (code)<br/>fees, tax, highest bid"]
        F --> G[Explained report]
    end
    G --> H{You approve}
    subgraph P2["Phase 2: buy (not built)"]
        H --> I[Bid up to the limit] --> J[Item arrives and is checked]
    end
    subgraph P3["Phase 3: sell (not built)"]
        J --> K["Listing writer (agent)"] --> N{You approve}
        N --> O[eBay listing]
        N --> Q[Facebook Marketplace draft]
    end
    O --> R[Real sale price]
    Q --> R
    R -.->|corrects the assumptions| F
```

## How it decides something is undervalued

1. **The Identifier** turns the listing into facts: metal, purity, weight, stones, brand. Purity and weight need a
   quote from the listing. Code checks that the quote is really there and drops the fact if it is not.
2. **The Price researcher** looks for the same item elsewhere. Code keeps a comparable only if its link and its
   price both appeared in a search result, so an invented sale cannot get through.
3. **The Skeptic** tries to talk you out of it. It rejects bad comparables, lists risks, sets a cut to the resale
   price, and can stop a purchase outright. It never sees the profit math.
4. **The Decision** is ordinary code. It works out two exits, selling on eBay and selling for metal value, and takes
   the better one that has enough evidence:

   ```
   eBay:   low end of comparables x (1 - risk cut) - eBay fees - shipping
   metal:  grams x purity x today's spot price x 85% - shipping
   highest bid = (what you can spend and still profit - inbound shipping) / (1 + buyer's premium) / (1 + tax)
   ```

5. **The report** restates the record. It is written by code, so it cannot add a reason that was not used.

The answers are: undervalued (under the limit at the current bid), undervalued below a price, not undervalued, not
enough evidence, or avoid. "Not enough evidence" is a normal and common answer.

Agents read and judge. Code does the arithmetic, checks the agents' sources and applies the rules.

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

## Adding another auction site

Write a class in `broker/sources/` with a `fetch()` that returns `Lot` objects, and call it from `scan`. Everything
after the scout is the same for every site.
