# Ai-Broker

Agents that read auction listings, work out what each item would resell for, and explain how they got there.
The first source is [usauctionbrokers.com](https://usauctionbrokers.com/).

**Working now:** finding lots and judging whether they are undervalued.
**Designed, not built:** bidding, and listing on eBay and Facebook Marketplace. See [the architecture](docs/ARCHITECTURE.md).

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

The site shows the current bid only after you sign in, so each result is a price limit: "undervalued if you can win
it for $571 or less". To compare against real bids, copy them into `bids.csv` with the columns
`lot_id,current_bid,shipping` and add `--bids bids.csv`.

## Where things are

| Path | What it is |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The whole system, including the parts not built yet |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | What was asked for, what was decided, and open questions |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | What was tested, what it showed, what to try next |
| [connectors/](connectors/README.md) | The space for your MCP servers |
| [config.toml](config.toml) | Fees, taxes, profit target and every assumption |
| `broker/` | The code |
| `data/` | Downloads and reports. Stays on your computer, never published |

The limits it gives are estimates from public information, not appraisals. Check an item yourself before you bid.
