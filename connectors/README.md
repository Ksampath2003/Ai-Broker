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

## The programs in databases/

`databases` lets an agent run the programs in [databases/](../databases/README.md), one for each site and feed this project
reads. It is what answers `python -m broker ask "question"`. It only reads, and the price researcher cannot see it, because
it shows bids.

## Current bids from your account

The site shows current bids and shipping only to signed-in members. `live_bids` reads them through your account. Sign in
once:

```bash
.venv/bin/python -m broker.live_bids
```

A separate Chrome window opens on the site's login page. Sign in there, then press Cmd+Q in that window. It then reads one
lot to check that it works. **The site ends each sign-in after 24 hours**, so run the same command again when the tool
says you are not signed in.

- **Tool:** `current_bids(lot_ids)`, up to 20 lots. Each row has `lot_id`, `current_bid`, `shipping`, `checked_at` and
  `error`. A value is empty when the page shows no amount. It gives an error, never a guess, when you are signed out.
- **If a lot fails, reading stops there.** Lots already read are kept, and the rest come back with the reason in `error`.
  "Too Many Requests" means leave the site alone for a while. Do not retry in a loop.
- **It goes slowly.** The site answers about one request a second and refuses more. Pages are loaded 4 seconds apart, with
  scripts and pictures off, so each lot costs the site one request.
- **It only reads.** It loads a lot's page and takes the amounts printed on it. It cannot press a button or bid.
- **Your sign-in stays on your Mac**, in its own Chrome profile under `~/Library/Application Support/Broker/`. That is
  outside this folder, so it is never published. Delete that folder to remove the sign-in.
- **The price researcher cannot see bids**, so a bid cannot sway its estimate of what an item is worth.
- **State on 2026-12-22:** working. Reads failed from 2:17 to 2:58 PM because pages loaded with scripts on went over the
  site's limit; that is fixed. A long list has not been read since the fix. How a lot with no bids looks is still a guess.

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
The researcher can call only `read_tools`, and cannot see the others.
Tools under `ask_tools` go only to the agent behind `python -m broker ask`.

## eBay sold prices

A listing price is what a seller hopes for. A sold price is what a buyer paid, so it is the best evidence of what you
could resell an item for. Web search rarely finds one, which is why many lots end as "not enough evidence".

Checked on 2026-12-22. One search is one request and returns up to 240 sales.

| Service | Free each month | First paid plan | Good to know |
|---|---|---|---|
| [eBay Sold Listings API](https://ebaysoldlistingsapi.com) | 50 searches | $9.99 for 3,000 | Its sample reply has the link, date and condition, and it offers the real Best Offer price |
| [CompsAPI](https://compsapi.com) | 100 searches | $9 for 5,000 | 3 years of history. Confirm that each sale has a link, which this project needs |
| [Trawl on Apify](https://apify.com/trawl/ebay-sold-listings-api) | About 2,000 sales | $2.50 per 1,000 sales | Charges per sale returned, so broad searches cost more |
| [eBay Product Research](https://www.ebay.com/help/selling/selling-tools/terapeak-research?id=4853) | Free to sellers | None | eBay's own tool, up to 3 years. You look things up by hand; it cannot plug in here |

Reviewing 100 lots with two searches each takes 200 searches. **Test on a free allowance first, then expect about $10 a
month.**

None of the three paid services claims a licence from eBay. eBay's terms bar scraping, so a service could stop working
without notice. Pay monthly, not yearly.

To plug one in, copy `servers/example_prices.py` and use the commented `ebay_sold` block in `connectors.toml`.
