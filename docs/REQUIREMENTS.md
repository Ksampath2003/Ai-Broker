# What Kavin asked for

A running record of requests and decisions, so nothing depends on chat history. Budget and profit numbers are kept in
`data/`, which is not published, for as long as this repo is public.

## Requests

| Date | Request | Status |
|---|---|---|
| 2026-12-22 | Keep everything in the Broker folder and on GitHub | Ongoing. Reports, bids and keys stay on the Mac because the repo is public |
| 2026-12-22 | Use Python and several agents to search usauctionbrokers.com for undervalued items | Built |
| 2026-12-22 | Write an architecture | [Done](ARCHITECTURE.md) |
| 2026-12-22 | Start with finding items and working out which are undervalued | Built |
| 2026-12-22 | Experiment to see whether the agents are any good | [First round done](EXPERIMENTS.md) |
| 2026-12-22 | Explain how each judgment was reached, using the listing's details | Built. Every report shows quotes, comparables, risks and math |
| 2026-12-22 | Make a space for MCP servers Kavin will write: Reddit, eBay sold data, auction and niche scrapers | [Ready](../connectors/README.md) |
| 2026-12-22 | Post items for sale on eBay and Facebook Marketplace automatically | Replaced by the research-only scope below |
| 2026-12-22 | Run all project threads on Opus 5.6 at extra-high effort | Applies to project threads, not to the agents in this code |
| 2026-12-22 | Ask questions to make this better | Asked, listed below |
| 2026-12-22 | Put these free APIs in the MCP: PCGS, eBay Browse, MetalCharts, Metal Sentinel, OpenFacet | [Built](../connectors/README.md). OpenFacet works now, three need keys, and eBay is off until its licence question is settled |
| 2026-12-22 | Simulate: explain which lots it would have bought within a set budget | Built: `python -m broker simulate` |
| 2026-12-22 | Read current bids through the MCP, using Kavin's account | [Built](../connectors/README.md#current-bids-from-your-account), read-only. Working since Kavin signed in on 2026-12-22 |
| 2026-12-22 | Explain eBay sold-price services and their cost | [Done](../connectors/README.md#ebay-sold-prices) |
| 2026-12-22 | Make just a basic architecture for Kavin to complete, starting with only the research and analysis agents, with all files in `~/Developer/Broker` | [Done](ARCHITECTURE.md) |
| 2026-12-26 | List every database that is read, one commented Python file for each, which the agent runs to get current information when asked | Built: [databases/](../databases/README.md) and `python -m broker ask` |

## Open questions

| Question | Until then |
|---|---|
| Which eBay sold-price service, if any? | Free allowances only |
| What does a local gold buyer pay, as a share of metal value? | Assumes 85% |
| What do local Facebook Marketplace buyers pay, compared with eBay? | Assumes 75% |
| Will there be a resale certificate? | Assumes 7% sales tax on purchases |

## Decisions

| Date | Decision |
|---|---|
| 2026-12-22 | Simulation only for now. No real money. The budget is in `data/private.toml`, which is not published |
| 2026-12-22 | Keep the profit target at 25% and $30 after all costs |
| 2026-12-22 | Look at solid gold, silver and bullion coins first. Art, gemstones and designer goods wait for sold prices |
| 2026-12-22 | Research tool only. It explains what it would buy if it had money and never buys or sells. The goal it plans for is a profit from gold or silver buyers, eBay or Facebook Marketplace, using public data and APIs |
| 2026-12-22 | If bidding is ever added, Kavin approves every bid |
| 2026-12-22 | The agents in this code run on Opus 5.6 |
| 2026-12-22 | Start with only the agents that research items and analyze what is good to buy. Kavin completes the rest |
| 2026-12-22 | Run no more experiments until Kavin has supplied the API keys. Read as PCGS, MetalCharts and Metal Sentinel; eBay waits on permission. Checking that a key works is fine |
| 2026-12-26 | Only bars and coins, only in the USA, and only lots that ship. Gold, silver, platinum and palladium |
| 2026-12-26 | The profit target is now 7.5% after all costs and can be changed on the page that `buylist` writes. That page ignores the $30 minimum |
| 2026-12-26 | `buylist` prices each lot at what one real buyer is bidding today. It is still a simulation |
