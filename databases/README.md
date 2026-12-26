# The databases this project reads

One Python file for each. The top of every file says what the site is, what it gives, which pages it reads, whether it needs
a key or a sign-in, and the site's rules. They only read. None of them can bid, buy, sell or post.

## The list

| Program | Database | What you get | Key or sign-in |
|---|---|---|---|
| [kbid.py](kbid.py) | [K-BID](https://www.k-bid.com) | Open US coin and bar lots with current bids. Final prices of finished lots | None |
| [bullock.py](bullock.py) | [Matthew Bullock Auctioneers](https://www.bullockauctioneers.com) | Open lots in its weekly bullion sales with current bids. Final prices of finished lots | None |
| [usauctionbrokers.py](usauctionbrokers.py) | [usauctionbrokers.com](https://usauctionbrokers.com) | Open coin and bar lots with starting bids | None |
| [usauctionbrokers_bids.py](usauctionbrokers_bids.py) | usauctionbrokers.com, member view | Current bid and shipping of the lots you name | Your sign-in, every 24 hours |
| [pure.py](pure.py) | [Pure](https://www.collectpure.com) | What a real buyer is bidding today for a bar or coin | None |
| [gold_api.py](gold_api.py) | [gold-api.com](https://gold-api.com) | Gold, silver, platinum and palladium prices | None |
| [metalcharts.py](metalcharts.py) | [MetalCharts](https://metalcharts.org) | Gold, silver and platinum prices | `METALCHARTS_API_KEY` |
| [metal_sentinel.py](metal_sentinel.py) | [Metal Sentinel](https://metal-sentinel.com) | The same, as a backup | `RAPIDAPI_KEY` |
| [pcgs.py](pcgs.py) | [PCGS](https://www.pcgs.com) | Past sales and the guide price of a graded coin | `PCGS_API_TOKEN` |
| [openfacet.py](openfacet.py) | [OpenFacet](https://openfacet.net) | Diamond prices. Not used for bars and coins | None |
| [ebay.py](ebay.py) | [eBay](https://www.ebay.com) | Asking prices. Switched off until eBay agrees to this use | `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` |

[common.py](common.py) is not a database. It holds what the programs share. The four that need a key have never met the real
service, so expect to fix something small on the first run.

## Run one

Run these from the project folder.

```bash
.venv/bin/python -m databases
```

That lists every database and says which are ready. Then ask one:

```bash
.venv/bin/python -m databases.kbid silver eagle
```

```bash
.venv/bin/python -m databases.kbid morgan dollar --finished
```

```bash
.venv/bin/python -m databases.pure silver eagle
```

- `--finished` shows what finished lots sold for (K-BID and Matthew Bullock). Early bids look cheap, so trust these instead.
- `--limit 5` shows fewer rows, and `--json` gives the same answer to another program.
- `bullock` and `usauctionbrokers` read a whole site, which takes a few minutes. Asked again within 10 minutes, they reuse
  that reading and show its time. `--fresh` reads again.

## Let the agent run them

```bash
.venv/bin/python -m broker ask "What is Pure paying for a Silver Eagle, and what do they really sell for on K-BID?"
```

The agent picks the programs, runs them and answers with the figures, the time and the links. It reaches them through
[connectors/servers/databases.py](../connectors/servers/databases.py). A Claude session opened in this folder is told about
them in [CLAUDE.md](../CLAUDE.md).

## Add one

Copy a short file such as [gold_api.py](gold_api.py), change `ABOUT` and `read`, and add its name to `NAMES` in
[\_\_init\_\_.py](__init__.py) and to the table above. Read the site's `robots.txt` and terms first, and write what you find in
[docs/SITE_RULES.md](../docs/SITE_RULES.md).
