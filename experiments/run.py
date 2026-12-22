"""Experiments that ask: are the agents any good? Run from the project folder.

  python experiments/run.py reading   real listings: does the Identifier read them correctly?
  python experiments/run.py traps     planted traps: does the team beat one agent doing everything?
  python experiments/run.py repeat    real lots twice: does it say the same thing again?
  python experiments/run.py sources   diamond lots with and without the free APIs: do they help?
  python experiments/run.py backtest  prices you paid or saw: were the limits right? (needs data/outcomes.csv)

Each writes full detail to data/experiments/ (private) and prints a summary.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel  # noqa: E402

from broker import config, connectors  # noqa: E402
from broker.__main__ import load_lots  # noqa: E402
from broker.agents import identifier  # noqa: E402
from broker.llm import AgentError, ask  # noqa: E402
from broker.models import Case, Comp, Lot, Research  # noqa: E402
from broker.free_apis import metal_spot  # noqa: E402
from broker.money import metal_value  # noqa: E402
from broker.pipeline import appraise  # noqa: E402
from broker.screen import rough_metal_value, shortlist  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = config.DATA / "experiments"
CFG = config.load()


def save(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1))


def in_parallel(function, items: list) -> list:
    def safe(item):
        try:
            return function(item)
        except AgentError as error:
            return {"error": str(error), "item": str(item)[:200]}
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(safe, items))


def split_errors(rows: list[dict]) -> list[dict]:
    failed = [row for row in rows if "error" in row]
    for row in failed:
        print("RUN FAILED:", row)
    return [row for row in rows if "error" not in row]


def close(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= 0.02 * max(abs(a), abs(b))


# ---- reading -------------------------------------------------------------

def reading() -> None:
    labels = json.loads((HERE / "labels.json").read_text())["lots"]
    lots, spot = {lot.lot_id: lot for lot in load_lots()}, metal_spot()["usd_per_troy_ounce"]

    def one(lot_id: str) -> dict:
        lot, want = lots[lot_id], labels[lot_id]
        facts, dropped, reply = identifier.run(lot, CFG)
        value, _ = metal_value(Case(lot=lot, facts=facts, spot=spot))
        rough = rough_metal_value(lot, spot)
        row = {"lot_id": lot_id, "want": want, "facts": facts.model_dump(), "dropped": dropped,
               "metal_value": value, "regex_value": rough, "cost": reply.cost_usd,
               "weight_ok": close(facts.weight_g, want["weight_g"])}
        # Purity only matters when the metal is solid; plated items may carry either answer.
        row["purity_ok"] = None if not want["solid"] else close(facts.purity, want["purity"])
        if want["usable_metal"] is not None:
            row["metal_ok"] = bool(value) == want["usable_metal"]
            row["regex_ok"] = bool(rough) == want["usable_metal"]
        if want.get("must_flag"):
            row["flag_ok"] = any(want["must_flag"] in flag.lower() for flag in facts.red_flags)
        return row

    rows = split_errors(in_parallel(one, list(labels)))
    save("reading", rows)
    for name in ("weight_ok", "purity_ok", "metal_ok", "regex_ok", "flag_ok"):
        scored = [row for row in rows if row.get(name) is not None]
        print(f"{name}: {sum(row[name] for row in scored)}/{len(scored)}"
              f"  misses: {[row['lot_id'] for row in scored if not row[name]]}")
    print(f"facts or quotes dropped by the quote check: {sum(len(row['dropped']) for row in rows)}")


# ---- traps ---------------------------------------------------------------

class SoloAnswer(BaseModel):
    max_bid: float
    reasoning: str


SOLO = """You value auction lots for a reseller. From the listing and comparable prices, give the highest bid
(max_bid, in dollars) that still leaves at least 25% and $30 profit after a 21% buyer's premium, 7% purchase tax,
$40 inbound shipping, $12 outbound shipping and about 15% selling fees. Metal can also be sold for 85% of its melt
value. Use 0 if it should not be bought. Explain your reasoning."""


def traps(repeats: int = 2) -> None:
    data = json.loads((HERE / "traps.json").read_text())

    def one(job: tuple[dict, int]) -> dict:
        t, run = job
        lot = Lot(source="trap", lot_id=t["id"], url="https://example.com", title=t["title"],
                  description=t["description"], premium_pct=21, starting_bid=1)
        research = Research(comps=[Comp(**c) for c in t["comps"]], notes="Comparables supplied for a test.")
        case = appraise(lot, data["spot"], CFG, research=research)
        solo = ask(SOLO, f"Spot per troy ounce: {data['spot']}\n<listing>\n{lot.text}\n</listing>\n"
                         f"<comparables>\n{json.dumps(t['comps'])}\n</comparables>", SoloAnswer, CFG)
        team_bid, solo_bid = case.decision.max_bid or 0, solo.value.max_bid
        return {"id": t["id"], "type": t["type"], "run": run, "range": [t["min"], t["max"]],
                "team_bid": team_bid, "team_verdict": case.decision.verdict, "solo_bid": solo_bid,
                "team_ok": t["min"] <= team_bid <= t["max"], "solo_ok": t["min"] <= solo_bid <= t["max"],
                "team_cost": sum(c["cost_usd"] for c in case.calls), "solo_cost": solo.cost_usd,
                "case": case.model_dump(), "solo_reasoning": solo.value.reasoning}

    rows = split_errors(in_parallel(one, [(t, run) for t in data["cases"] for run in range(repeats)]))
    save("traps", rows)
    print(f"{'case':22}{'run':>4}{'allowed':>14}{'team':>8}{'solo':>8}")
    for row in rows:
        low, high = row["range"]
        print(f"{row['id']:22}{row['run']:>4}{f'{low}-{high}':>14}{row['team_bid']:>8.0f}{row['solo_bid']:>8.0f}"
              f"  team {'ok' if row['team_ok'] else 'WRONG'}, solo {'ok' if row['solo_ok'] else 'WRONG'}")
    for arm in ("team", "solo"):
        for kind in ("trap", "good"):
            group = [row for row in rows if row["type"] == kind]
            print(f"{arm} {kind}: {sum(row[arm + '_ok'] for row in group)}/{len(group)}")
        print(f"{arm} list-price cost: ${sum(row[arm + '_cost'] for row in rows):.2f}")


# ---- repeat --------------------------------------------------------------

def repeat(top: int = 6, others: int = 6) -> None:
    lots, spot = load_lots(), metal_spot()["usd_per_troy_ounce"]
    chosen = shortlist(lots, spot, top)
    rest = [lot for lot in lots if lot not in chosen]
    chosen += random.Random(1).sample(rest, others)
    mcp = connectors.for_researcher(connectors.load())

    def one(job: tuple[Lot, int]) -> dict:
        lot, run = job
        case = appraise(lot, spot, CFG, mcp=mcp)
        return {"lot_id": lot.lot_id, "run": run, "case": case.model_dump()}

    rows = split_errors(in_parallel(one, [(lot, run) for lot in chosen for run in (0, 1)]))
    save("repeat", rows)
    same = pairs = 0
    gaps, comps, sold, dropped, cost = [], 0, 0, 0, 0.0
    for lot in chosen:
        runs = [row["case"] for row in rows if row["lot_id"] == lot.lot_id]
        shown = [(r["decision"]["verdict"], r["decision"]["route"], r["decision"]["max_bid"]) for r in runs]
        print(lot.lot_id, lot.title[:50], shown)
        for r in runs:
            comps += len(r["research"]["comps"])
            sold += sum(c["kind"] == "sold" for c in r["research"]["comps"])
            dropped += len(r["dropped_comps"])
            cost += sum(c["cost_usd"] for c in r["calls"])
        if len(runs) == 2:
            pairs += 1
            same += shown[0][0] == shown[1][0]
            bids = [s[2] for s in shown]
            if all(bids):
                gaps.append(abs(bids[0] - bids[1]) / max(bids))
    print(f"same verdict: {same}/{pairs}; bid gap between runs: {[f'{g:.0%}' for g in gaps]}")
    print(f"comparables kept by the link check: {comps} ({sold} sold), thrown out: {dropped}; list-price cost ${cost:.2f}")


# ---- sources -------------------------------------------------------------

# Lots with a main diamond that is not lab-grown and has a stated weight, color and clarity.
DIAMOND_LOTS = ["3981216", "3980628", "3981333", "3980636", "3981093", "3980982"]


def sources() -> None:
    lots, spot = {lot.lot_id: lot for lot in load_lots()}, metal_spot()["usd_per_troy_ounce"]
    mcp = connectors.for_researcher(connectors.load())

    def one(job: tuple[str, bool]) -> dict:
        lot_id, with_apis = job
        case = appraise(lots[lot_id], spot, CFG, mcp=mcp if with_apis else None)
        return {"lot_id": lot_id, "with_apis": with_apis, "case": case.model_dump()}

    chosen = [lot_id for lot_id in DIAMOND_LOTS if lot_id in lots]
    rows = split_errors(in_parallel(one, [(lot_id, arm) for lot_id in chosen for arm in (False, True)]))
    save("sources", rows)
    for row in rows:
        d, r = row["case"]["decision"], row["case"]["research"]
        used = [tool for call in row["case"]["calls"] for tool in call["tools"] if tool.startswith("mcp__")]
        print(row["lot_id"], "with APIs   " if row["with_apis"] else "without APIs", d["verdict"], d["route"], d["max_bid"],
              [(c["kind"], c["price_usd"], c["same_item"]) for c in r["comps"]], used)
    for arm in (False, True):
        group = [row["case"] for row in rows if row["with_apis"] == arm]
        print(f"{'with' if arm else 'without'} APIs: {sum(bool(c['research']['comps']) for c in group)}/{len(group)} lots got a "
              f"comparable, list-price cost ${sum(call['cost_usd'] for c in group for call in c['calls']):.2f}")


# ---- backtest ------------------------------------------------------------

def backtest() -> None:
    """data/outcomes.csv: lot_id,resale_price  (what a reviewed lot, or its twin, really sold for)."""
    path = config.DATA / "outcomes.csv"
    if not path.exists():
        raise SystemExit(f"Add {path} with columns lot_id,resale_price first.")
    with path.open() as handle:
        real = {row["lot_id"]: float(row["resale_price"]) for row in csv.DictReader(handle)}
    errors = []
    for file in sorted((config.DATA / "runs").glob("*/cases.json")):
        for case in json.loads(file.read_text()):
            guess, truth = case["decision"]["resale_price"], real.get(case["lot"]["lot_id"])
            if guess and truth:
                errors.append((guess - truth) / truth)
                print(case["lot"]["lot_id"], f"expected ${guess:,.0f}, real ${truth:,.0f}, off by {errors[-1]:+.0%}")
    if errors:
        print(f"median error {median(errors):+.0%}; guessed too high on {sum(e > 0 for e in errors)}/{len(errors)}")


if __name__ == "__main__":
    choices = {"reading": reading, "traps": traps, "repeat": repeat, "sources": sources, "backtest": backtest}
    if len(sys.argv) != 2 or sys.argv[1] not in choices:
        raise SystemExit(__doc__)
    config.load_env()
    choices[sys.argv[1]]()
