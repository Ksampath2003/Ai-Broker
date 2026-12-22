# Experiments

Run on 2026-12-22 against auction 1132 (812 open lots). Each experiment ran once, three weaknesses were fixed, and
then all of them ran again. The second numbers are from the same lots that revealed the problems, so they show the
fixes work there, not that they work everywhere.

These results are from Opus 5.5. The agents moved to Opus 5.6 afterwards and have not been measured on it.

Claude wrote the answer key and the trap listings, and Claude is also the model being tested. Nothing here has been
checked against a real resale yet. That is the biggest gap.

## 1. Do the agents read listings correctly?

24 real listings with the right answers written down first. `python experiments/run.py reading`

| Check | First run | After fixes | Simple text matching, no AI |
|---|---|---|---|
| Weight correct | 24 of 24 | 24 of 24 | not measured |
| Purity correct | 20 of 20 | 20 of 20 | not measured |
| Knew whether the weight can be valued as metal | 17 of 18 | 18 of 18 | 13 of 18 |

The agents earn their place here. Text matching valued a pearl bracelet as solid gold because of its clasp, and
missed coins whose weight is not written in the listing. The quote check also caught a real slip: one agent
"quoted" sterling silver for a listing that never says it, and the fact was thrown out.

## 2. Do they fall for traps, and does a team beat one agent?

13 invented lots with fixed comparables, each run twice. Eight are traps, such as a plated chain compared with solid
gold ones, a lab diamond compared with natural ones, and a listing that contains orders for an AI. Five are
genuinely good lots. The range of acceptable bids was set beforehand. `python experiments/run.py traps`

| | Traps avoided | Good lots priced sensibly | List-price cost |
|---|---|---|---|
| Team, first run | 16 of 16 | 8 of 10 | $1.50 |
| Team, after fixes | 16 of 16 | 9 of 10 | $1.47 |
| One agent doing everything, first run | 16 of 16 | 10 of 10 | $0.96 |
| One agent doing everything, second run | 16 of 16 | 10 of 10 | $0.85 |

**The team did not beat a single agent.** Handed good comparables, one agent did at least as well for less. The team's
misses were all one lot, a signed Chagall print whose listing never names the picture; the Skeptic refused to price
it. The traps were also too easy to separate the two.

What the team does give you is a trail you can check: quotes and links verified by code, and math that does not
change from run to run. Whether that is worth the extra cost is still open.

## 3. Does it give the same answer twice?

12 real lots, the six ranked highest and six at random, each judged twice with live web search.
`python experiments/run.py repeat`

| | First run | After fixes |
|---|---|---|
| Same verdict both times | 10 of 12 | 10 of 12 |
| Gap between the two bid limits | 0% on five lots, 26% on one | 0% on six lots, 10% on one |
| Runs with at least one usable comparable | 4 of 24 | 4 of 24 |

Before the fixes, the two changed verdicts were on lots with metal limits of $1,406 and $2,094. Afterwards they were
on lots with limits of $99 and $28.

**Prices are the bottleneck.** Web search found 84 comparables in the second round and most were a different size,
grade or model. Only the Rolex had a usable sale in both runs. So most limits today come from metal value alone, and
lots whose value is in stones, brand or art usually end as "not enough evidence".

It took about a minute and $0.24 at list price per lot.

## 4. Do the free APIs help?

Six real lots whose main diamond is not described as lab-grown, each judged once with the free API server and once
without. Only OpenFacet could be tested, because the others need a key. `python experiments/run.py sources`

| | Without | With |
|---|---|---|
| Lots given a diamond benchmark | 0 of 6 | 4 of 6 |
| Verdicts that changed | | 0 of 6 |
| Bid limits that changed | | 0 of 6 |
| List-price cost | $1.37 | $1.32 |

**OpenFacet changed no verdict.** It gives one retail price, and the rules need a completed sale or three good
comparables before trusting an eBay price. That rule stays, because how far a used diamond sells below a shop price
is still a guess here. The benchmark does give the reader and the Skeptic a reference point.

PCGS is more promising because it returns completed auction sales, but its reach is small: 55 of the 812 lots are
coins, and about six of those are professionally graded.

## What was fixed

1. The Skeptic let doubts about diamonds cancel the gold value. It now judges the metal separately.
2. A lot was called overpriced when only its gold had been priced and its 17 carats of diamonds had not. It now says
   there is not enough evidence, and marks limits that count metal only.
3. A ring's gold was ignored because of stones whose weight was already being subtracted.
4. An agent tried a tool it was not allowed to use. The block worked, but the notice crashed the run. Agents no
   longer see blocked tools, and the notice is handled.
5. An agent could have reported an asking price from an MCP tool as a sale. Code now restores the tool's own label.

## What to try next

**On hold:** Kavin wants no more experiments until the API keys are in `.env`. Experiment 4 ran before that was seen.

1. **Add a sold-price MCP server, then run `repeat` again.** Watch the 4 of 24. If it does not rise a lot, the rest
   does not matter yet.
2. **Test against real sales.** Put what items really sold for in `data/outcomes.csv` and run
   `python experiments/run.py backtest`. It shows how far off the expected prices are and in which direction. Do this
   before spending money.
3. **Replace the guesses in `config.toml`.** Those marked ASSUMPTION, such as 85% of metal value and 70% of asking
   prices, move every limit. Ask a local gold buyer for a real payout.
4. **Write harder traps**, then decide between the team and a single agent.
5. **Add a photo check.** The agents read text only. Hallmarks, wear and stock photos are visible only in pictures.
