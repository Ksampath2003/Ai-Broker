# Ai-Broker

Agents that read auction listings, work out what each item would resell for, and explain how they got there.
The first source is [usauctionbrokers.com](https://usauctionbrokers.com/).

**Working now:** finding lots and judging whether they are undervalued.
**For you to complete:** the list in [the architecture](docs/ARCHITECTURE.md#for-you-to-complete).
**Later:** bidding, and listing on eBay and Facebook Marketplace.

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

`simulate` shows which reviewed lots it would have bought with your budget, and why. It spends nothing. Set the
budget in `data/private.toml`, which is never published:

```toml
[simulation]
budget = 500
```

```bash
.venv/bin/python -m broker simulate
```

The site shows the current bid only after you sign in, so each result is a price limit: "undervalued if you can win
it for $571 or less". To compare against real bids, copy them into `bids.csv` with the columns
`lot_id,current_bid,shipping` and add `--bids bids.csv`.

## Where things are

| Path | What it is |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The research and analysis agents, and what is left for you to complete |
| [docs/SITE_RULES.md](docs/SITE_RULES.md) | Rules of each site, safety, and notes on buying and selling later |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | What was asked for, what was decided, and open questions |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | What was tested, what it showed, what to try next |
| [connectors/](connectors/README.md) | The space for your MCP servers |
| [config.toml](config.toml) | Fees, taxes, profit target and every assumption |
| `broker/` | The code |
| `data/` | Downloads and reports. Stays on your computer, never published |

The limits it gives are estimates from public information, not appraisals. Check an item yourself before you bid.
