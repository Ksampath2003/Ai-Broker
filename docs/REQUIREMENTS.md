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
| 2026-12-22 | Post items for sale on eBay and Facebook Marketplace automatically | Designed, not built. Facebook has no public posting tool that we found |
| 2026-12-22 | Run all project threads on Opus 5.6 at extra-high effort | Applies to project threads, not to the agents in this code |
| 2026-12-22 | Ask questions to make this better | Asked, listed below |
| 2026-12-22 | Put these free APIs in the MCP: PCGS, eBay Browse, MetalCharts, Metal Sentinel, OpenFacet | [Built](../connectors/README.md). OpenFacet works now, three need keys, and eBay is off until its licence question is settled |
| 2026-12-22 | Make just a basic architecture for Kavin to complete, starting with only the research and analysis agents, with all files in `~/Developer/Broker` | [Done](ARCHITECTURE.md) |

## Open questions

Until Kavin answers, the code keeps doing what the "Today" column says.

| # | Question | Today | Suggested |
|---|---|---|---|
| 1 | How much can it spend per item, and in total? | No cap | Set a cap until tested against real sales |
| 2 | What profit makes an item worth it? | The targets in `config.toml` | Keep them |
| 3 | Which items first? | Ranks all categories | Solid gold, silver and bullion coins |
| 4 | Is there an account on the auction site, to see current bids? | Bids come from `bids.csv` | Copy bids by hand for lots of interest |
| 5 | Is there a monthly budget for eBay sold prices? | Web search only | Compare providers, then build that MCP server first |
| 6 | Should it ever bid without asking? | It cannot bid | Kavin approves each bid, because bids are final |
| 7 | Is there a resale certificate or a local gold buyer? | Assumes 7% tax and 85% of metal value | Replace both guesses with real numbers |
| 8 | Should the agents in this code run on Opus 5.6? | Opus 5.5 | Compare the two once sold prices are available |

## Decisions

| Date | Decision |
|---|---|
| 2026-12-22 | Start with only the agents that research items and analyze what is good to buy. Kavin completes the rest |
| 2026-12-22 | Run no more experiments until Kavin has supplied the API keys. Read as PCGS, MetalCharts and Metal Sentinel; eBay waits on permission. Checking that a key works is fine |
