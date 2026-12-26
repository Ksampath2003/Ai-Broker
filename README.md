# Ai-Broker

A research tool. It reads auction listings and explains what it would buy if it had money, to resell at a profit to a
gold or silver buyer, on eBay, or on Facebook Marketplace.

**It never buys, bids, sells or posts anything.** It works from public data and data APIs. The first source is
[usauctionbrokers.com](https://usauctionbrokers.com/).

What is left to complete is listed in [the architecture](docs/ARCHITECTURE.md#for-you-to-complete).

## Run it

It needs Python 3.11 or newer and Claude Code signed in on the same computer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m broker scan
.venv/bin/python -m broker find --limit 10
```

`scan` downloads every open lot. `find` ranks them, sends the top ones to the agents and writes an explained
report to `data/runs/<time>/report.md`. To review one lot, use `--lot 3981246`.

`simulate` shows which reviewed lots it would buy with your budget, why, and where each would sell best. It spends nothing. Set the
budget in `data/private.toml`, which is never published:

```toml
[simulation]
budget = 500
```

```bash
.venv/bin/python -m broker simulate
```

`buylist` needs no agent. It matches open bars and coins on usauctionbrokers.com, K-BID and Matthew Bullock Auctioneers to
what a real buyer, [Pure](https://www.collectpure.com/order-sheet), is bidding today, and writes `data/buylist.html`: what to
buy, the most to bid, every cost and why. The profit target can be moved on the page. Run `scan` first.

Each limit is also held against what similar lots really sold for on K-BID and Matthew Bullock. Those final prices are kept in
`data/sold.json` and grow with every run. A lot counts as worth a bid when one in ten similar lots closed at or under its limit.

```bash
.venv/bin/python -m broker buylist
```

`ask` lets an agent run the programs in [databases/](databases/README.md), one for each site this project reads, and answer with
current figures and links. You can also run each program yourself.

```bash
.venv/bin/python -m broker ask "What is Pure paying for a Silver Eagle right now?"
.venv/bin/python -m databases.kbid silver eagle
```

`find`, `simulate` and `buylist` check current bids and shipping through your own signed-in account
([setup](connectors/README.md#current-bids-from-your-account)). Without a sign-in, each result is only a price limit.
You can also copy bids into `bids.csv` with the columns `lot_id,current_bid,shipping` and give `find` `--bids bids.csv`.

## Where things are

| Path | What it is |
|---|---|
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | What the code does today, step by step |
| [docs/METAL_DESIGN.md](docs/METAL_DESIGN.md) | The plan it is being built towards, from finding a lot to selling it |
| [docs/METAL_SOURCES.md](docs/METAL_SOURCES.md) | Where to buy metals below value, and which sites a program can read |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The research and analysis agents, and what is left for you to complete |
| [docs/SITE_RULES.md](docs/SITE_RULES.md) | Rules of each site, and safety |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | What was asked for, what was decided, and open questions |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | What was tested, what it showed, what to try next |
| [databases/](databases/README.md) | One program for each site and feed this project reads, and the list of them |
| [connectors/](connectors/README.md) | The space for your MCP servers |
| [config.toml](config.toml) | Fees, taxes, profit target and every assumption |
| `broker/` | The code |
| `data/` | Downloads and reports. Stays on your computer, never published |

The limits it gives are estimates from public information, not appraisals. Check an item yourself before you bid.
