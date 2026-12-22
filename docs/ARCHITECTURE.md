# Architecture

The first version has one job: research auction items and work out which are good to buy. It does not bid, buy or sell.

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

`broker/pipeline.py` runs them in this order. `broker/models.py` defines what each one hands to the next.

Agents read and judge. Code does the math and checks that every quote and link is real.

## How it picks a good item

1. Estimate what you would get by selling it on eBay, and by selling it for its metal.
2. Take the better one that has enough evidence, then subtract fees and shipping.
3. Work back to the highest bid that still leaves your target profit after the premium, tax and shipping.
4. If the price evidence is too thin, say "not enough evidence" instead of guessing.

## For you to complete

These all run today with a default or a gap. Work from the top, because the first two matter most.

| # | What to complete | Where | You know it works when |
|---|---|---|---|
| 1 | Add your API keys: PCGS, MetalCharts, Metal Sentinel | Copy `.env.example` to `.env` | `broker connectors` no longer says a tool is off, and `find` lists your metal feed |
| 2 | Add a source of eBay sold prices | Copy `connectors/servers/example_prices.py`, then add a block to `connectors/connectors.toml` | `broker connectors` says it is ready |
| 3 | Set your profit target, and replace each guess marked ASSUMPTION | `config.toml` | No ASSUMPTION is left |
| 4 | Choose which items to look at first | `score()` in `broker/screen.py` | `find` starts with items you would really buy |
| 5 | Teach the agents what you know, such as brands to avoid | The `SYSTEM` text at the top of each file in `broker/agents/` | The reports raise the points you would raise |
| 6 | Run the experiments, once the keys are in | `experiments/run.py` | See [the results so far](EXPERIMENTS.md) |

Check a server with `.venv/bin/python -m broker connectors`, and check the code with `.venv/bin/python -m pytest -q`.
Neither uses an agent.

## Adding to it

- **Another agent:** copy `broker/agents/skeptic.py`, define what it returns in `broker/models.py`, and call it in
  `broker/pipeline.py`.
- **Another data source:** add an MCP server. [connectors/README.md](../connectors/README.md) has the steps.
- **Another auction site:** write a class in `broker/sources/` whose `fetch()` returns `Lot` objects, and call it from
  `scan` in `broker/__main__.py`.

Buying and selling come later. Notes on them, the rules of each site and the safety measures are in
[SITE_RULES.md](SITE_RULES.md).
