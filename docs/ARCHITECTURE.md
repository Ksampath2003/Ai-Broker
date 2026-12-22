# Architecture

This is a research tool. It explains what it would buy if it had money, to make a profit by selling to a gold or
silver buyer, on eBay, or on Facebook Marketplace. It uses public data and data APIs. It never bids, buys, sells or
posts.

```mermaid
flowchart TD
    A["Scout (code)<br/>downloads and ranks auction lots"] --> B
    subgraph R["Research"]
        B["Identifier (agent)<br/>what is this item?"] --> C["Price researcher (agent)<br/>what does it sell for?"]
    end
    T["Web search and your MCP servers"] --> C
    subgraph N["Analysis"]
        D["Skeptic (agent)<br/>why might this be a mistake?"] --> E["Decision (code)<br/>what is the most you should pay?"]
    end
    C --> D
    E --> F["Report<br/>buy below this price, and why"]
    F --> G["Simulation (code)<br/>what it would buy with your budget"]
```

## The parts

| Part | Takes in | Hands on | File |
|---|---|---|---|
| Scout | Auction site | Lots, best candidates first | `broker/sources/usauctionbrokers.py`, `broker/screen.py` |
| Identifier | Listing text | Metal, purity, weight, stones, brand, with quotes | `broker/agents/identifier.py` |
| Price researcher | Those facts | Prices of similar items, with links | `broker/agents/researcher.py` |
| Skeptic | Facts and prices | Prices to reject, risks, how much to cut | `broker/agents/skeptic.py` |
| Decision | All of the above | Verdict and highest bid | `broker/money.py` |
| Report | The whole record | The explanation you read | `broker/report.py` |
| Simulation | Saved reviews and your budget | What it would buy, why, and where to sell it. Spends nothing | `broker/simulate.py` |

`broker/pipeline.py` runs them in this order. `broker/models.py` defines what each one hands to the next.

Agents read and judge. Code does the math and checks that every quote and link is real.

## How it picks a good item

1. Estimate what each of the three places to sell would leave in your hand:

   | Where | How it is worked out |
   |---|---|
   | Gold or silver buyer | Weight x purity x today's metal price x 85%, minus shipping |
   | eBay | Low end of similar sales, cut for risk, minus eBay's fees and shipping |
   | Facebook Marketplace | The eBay price x 75% for a local buyer, with no fee on pickup. Coins are left out |

2. Take the one that leaves the most and has enough evidence. The 85% and 75% are guesses until you have real numbers.
3. Work back to the highest bid that still leaves your target profit after the premium, tax and shipping.
4. If the price evidence is too thin, say "not enough evidence" instead of guessing.

## For you to complete

These all run today with a default or a gap. Work from the top, because the first two matter most.

| # | What to complete | Where | You know it works when |
|---|---|---|---|
| 1 | Add your API keys: PCGS, MetalCharts, Metal Sentinel | Copy `.env.example` to `.env` | `broker connectors` no longer says a tool is off, and `find` lists your metal feed |
| 2 | Add a source of [eBay sold prices](../connectors/README.md#ebay-sold-prices) | Copy `connectors/servers/example_prices.py`, then add a block to `connectors/connectors.toml` | `broker connectors` says it is ready |
| 3 | Use current bids from your account. The read-only tool `current_bids(lot_ids)` is built and needs you to [sign in once](../connectors/README.md#current-bids-from-your-account). `find` and `simulate` do not call it yet | `connectors/servers/live_bids.py`. Until then, use `bids.csv` | `simulate` shows real bids instead of limits |
| 4 | Replace each guess marked ASSUMPTION | `config.toml` | No ASSUMPTION is left |
| 5 | Adjust which items come first. Now it is solid metal and bullion coins that fit your budget | `[focus]` in `config.toml`, and `score()` in `broker/screen.py` | `find` starts with items you would really buy |
| 6 | Teach the agents what you know, such as brands to avoid | The `SYSTEM` text at the top of each file in `broker/agents/` | The reports raise the points you would raise |
| 7 | Run the experiments, once the keys are in | `experiments/run.py` | See [the results so far](EXPERIMENTS.md) |

Check a server with `.venv/bin/python -m broker connectors`, and check the code with `.venv/bin/python -m pytest -q`.
Neither uses an agent.

## Adding to it

- **Another agent:** copy `broker/agents/skeptic.py`, define what it returns in `broker/models.py`, and call it in
  `broker/pipeline.py`.
- **Another data source:** add an MCP server. [connectors/README.md](../connectors/README.md) has the steps.
- **Another auction site:** write a class in `broker/sources/` whose `fetch()` returns `Lot` objects, and call it from
  `scan` in `broker/__main__.py`.

The rules of each site and the safety measures are in [SITE_RULES.md](SITE_RULES.md).
