# Your MCP servers go here

An MCP server gives the Price researcher a new place to look. Put the code in `servers/`, describe it in
[connectors.toml](connectors.toml), and the researcher starts using it. Nothing else changes.

## The free APIs already here

| API | Used for | Key | State on 2026-12-22 |
|---|---|---|---|
| [OpenFacet](https://openfacet.net/en/api-docs/) | Diamonds | None | Working |
| gold-api.com | Metal prices | None | Working |
| [PCGS](https://www.pcgs.com/publicapi) | Coins: past auction sales and guide price | `PCGS_API_TOKEN` | Needs your key |
| [MetalCharts](https://metalcharts.org/metals-api) | Metal prices | `METALCHARTS_API_KEY` | Needs your key |
| [Metal Sentinel](https://metal-sentinel.com/endpoints) | Metal prices when MetalCharts fails | `RAPIDAPI_KEY` | Needs your key |
| [eBay Browse](https://developer.ebay.com/develop/api/buy/browse_api) | Asking prices | `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` | Switched off, see below |

Copy `.env.example` to `.env`, add the keys you have, and run the check under "Add one". A tool without its key is
left out and the rest still work. The ones that need a key were written from their docs and tested with made-up
replies, so expect to fix something small on the first real call.

What to know about each:

- **PCGS** allows 1,000 calls a day, and one lookup uses two. It needs the coin's PCGS number, which the agent finds by
  web search. Its past sales count as sold prices. Its guide price is a dealer asking price for a graded coin, so it
  is discounted, and an ungraded coin should never be matched to it.
- **OpenFacet** covers natural, GIA-graded diamonds in eight shapes, 0.01 to 6 carats. Prices come from online shops, so
  they count as retail. Lab-grown stones are refused. [Its terms](https://openfacet.net/en/terms) allow ordinary internal
  business use but not republishing the data.
- **MetalCharts** allows 200 calls a month free, and each `find` uses one. Its
  [terms](https://metalcharts.org/api-terms) allow commercial use.
- **Metal Sentinel** allows 7,500 calls a month free, and each `find` that needs it uses three.
- **Metal prices** come from MetalCharts or its backup, plus gold-api.com as a cross-check. The lower price is used, so
  one bad feed cannot push a limit up, and a gap over 2% is reported.

**eBay Browse is off for a reason.** It shows only items that have not sold. Also, eBay's
[API licence](https://developer.ebay.com/join/api-license-agreement) is quoted as barring the use of its data to
"suggest or model prices" for items on eBay without its consent, which is close to what this project does. The page
could not be opened to confirm the current wording. Ask eBay's developer support before setting `enabled = true`.

## Add one

1. Copy [servers/example_prices.py](servers/example_prices.py) and replace the made-up rows with your provider's data.
2. Put any key in `.env` in the project folder. The repo is public, so never put one in code or in `connectors.toml`.
3. Add a block to `connectors.toml` with `enabled = true`. Commented examples for eBay sold data and Reddit are there.
4. Check it:

```bash
.venv/bin/python -m broker connectors
```

It starts the server, calls each price tool once, and says what is wrong or that it is ready.

## What a price tool must return

A tool with `role = "prices"` returns a list of sales. It usually takes a `query`; if it takes something else, put sample
values under `test` in `connectors.toml`, as `free_apis` does.

| Field | Required | Notes |
|---|---|---|
| `title` | yes | As listed |
| `price_usd` | yes | A number |
| `kind` | yes | `"sold"`, `"asking"` or `"retail"` (new, from a shop). Only use `"sold"` if the sale completed |
| `url` | yes | A link that opens the sale. Records without one are thrown away |
| `date`, `condition` | no | Helps the agents judge the match |

A `role = "community"` tool, such as Reddit search, can return any text. It adds background, not prices.

## Reading and posting

List tools that look things up under `read_tools`. List tools that post, buy or change anything under `write_tools`.
Agents can call only `read_tools`, and cannot see the others.

## What to build first

A sold-price server for eBay. In testing, web search rarely produced a completed sale with a link, and that is the
main reason lots come back as "not enough evidence". See [the experiments](../docs/EXPERIMENTS.md).
