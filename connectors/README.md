# Your MCP servers go here

An MCP server gives the Price researcher a new place to look. Put the code in `servers/`, describe it in
[connectors.toml](connectors.toml), and the researcher starts using it. Nothing else changes.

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

A tool with `role = "prices"` takes a `query` and returns a list of sales:

| Field | Required | Notes |
|---|---|---|
| `title` | yes | As listed |
| `price_usd` | yes | A number |
| `kind` | yes | `"sold"` or `"asking"`. Only use `"sold"` if the sale completed |
| `url` | yes | A link that opens the sale. Records without one are thrown away |
| `date`, `condition` | no | Helps the agents judge the match |

A `role = "community"` tool, such as Reddit search, can return any text. It adds background, not prices.

## Reading and posting

List tools that look things up under `read_tools`. List tools that post, buy or change anything under `write_tools`.
Agents can call only `read_tools`. A tool in neither list is also blocked.

## What to build first

A sold-price server for eBay. In testing, web search rarely produced a completed sale with a link, and that is the
main reason lots come back as "not enough evidence". See [the experiments](../docs/EXPERIMENTS.md).
