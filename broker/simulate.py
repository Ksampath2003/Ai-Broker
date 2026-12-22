"""The simulation: which reviewed lots it would have bought with your budget, and why.

Plain code over saved reviews. It uses no agent, places no bid and spends nothing. The goal it plans for is a profit
from selling to a gold or silver buyer, on eBay, or on Facebook Marketplace, whichever leaves the most.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass

from . import config
from .models import Case
from .pipeline import add_live_bids
from .money import PLACES, decide, terms, total_cost
from .report import headline


@dataclass
class Pick:
    case: Case
    price: float        # the bid limit: the worst case, so rising bids cannot break the budget
    cost: float         # everything paid, including premium, tax and shipping
    profit: float


def latest_reviews(cfg: dict) -> list[Case]:
    """The newest review of each lot, with the math redone so changes to config.toml count."""
    cases = {}
    for file in sorted((config.DATA / "runs").glob("*/cases.json")):
        for row in json.loads(file.read_text()):
            cases[row["lot"]["lot_id"]] = Case.model_validate(row)
    for case in cases.values():
        case.decision = decide(case, cfg)
    return list(cases.values())


def in_focus(case: Case) -> bool:
    """Solid metal and bullion coins, because their metal value can be worked out."""
    kind = case.facts.kind
    return kind == "coin_bullion" or (kind in ("metal_jewelry", "gemstone_jewelry") and "metal" in case.decision.options)


def plan(cases: list[Case], budget: float, cfg: dict) -> tuple[list[Pick], list[tuple[Case, str]]]:
    """The set of lots with the most profit whose total cost stays under the budget, and why the others lost out."""
    options, passed = [], []
    for case in cases:
        d = case.decision
        if d.verdict not in ("UNDERVALUED", "UNDERVALUED_BELOW"):
            bid = case.lot.current_bid
            passed.append((case, f"The current bid of ${bid:,.0f} is at or over the ${d.max_bid:,.0f} limit."
                           if bid and d.max_bid and bid >= d.max_bid else headline(case)))
        elif not in_focus(case):
            passed.append((case, "Outside the current focus on solid metal and bullion coins."))
        else:
            price = d.max_bid
            cost = total_cost(price, *terms(case.lot, cfg), cfg)
            if cost >= budget:
                passed.append((case, f"Too big for the budget: about ${cost:,.0f} in all at its ${price:,.0f} limit."))
            else:
                options.append(Pick(case, price, cost, d.net_after_selling - cost))
    best: dict[int, tuple[float, list[Pick]]] = {0: (0.0, [])}      # money spent -> best profit and lots so far
    for pick in options:
        for spent, (gain, chosen) in list(best.items()):
            total = spent + math.ceil(pick.cost)
            if total < budget and gain + pick.profit > best.get(total, (-1.0, []))[0]:
                best[total] = (gain + pick.profit, [*chosen, pick])
    chosen = max(best.values(), key=lambda plan: plan[0])[1]
    passed += [(p.case, "A good candidate, but the chosen lots make better use of the budget.")
               for p in options if p not in chosen]
    return chosen, passed


def current_line(case: Case, cfg: dict) -> str:
    bid = case.lot.current_bid
    if bid is None:
        return "No current bid was found."
    cost = total_cost(bid, *terms(case.lot, cfg), cfg)
    return (f"The current bid is ${bid:,.0f}. If it closed there, it would cost ${cost:,.0f} in all and leave "
            f"${case.decision.net_after_selling - cost:,.0f} profit.")


def write(chosen: list[Pick], passed: list[tuple[Case, str]], budget: float, bids_note: str, cfg: dict) -> str:
    spent, profit = sum(p.cost for p in chosen), sum(p.profit for p in chosen)
    out = ["# Simulation: what it would buy", "",
           f"No money was spent and no bid was placed. Budget: under ${budget:,.0f} for everything, all costs included.", "",
           f"**Lots it would buy: {len(chosen)}. ${spent:,.0f} spent, ${profit:,.0f} expected profit.**", ""]
    out += [bids_note, "", "Totals assume each lot costs its full bid limit. If someone bids more than that, it would not buy.", ""]
    for p in chosen:
        case, d = p.case, p.case.decision
        out += [f"## {'Would buy' if case.lot.current_bid is not None else 'Possible, current bid unknown'}: {case.lot.title}", "", f"[Lot {case.lot.lot_id}]({case.lot.url}), closes {case.lot.end_time}", "",
                f"Bid up to ${d.max_bid:,.0f}. At ${p.price:,.0f} it costs ${p.cost:,.0f} in all and should bring "
                f"${d.net_after_selling:,.0f} after selling costs, a profit of ${p.profit:,.0f}.", "",
                current_line(case, cfg), "",
                "| Where to sell | In hand | Profit |", "|---|---|---|"]
        out += [f"| {PLACES[place]} | ${money:,.0f} | ${money - p.cost:,.0f} |" if (money := d.options.get(place))
                else f"| {PLACES[place]} | Not enough price evidence, or not allowed | |" for place in PLACES]
        out += ["", "Why:", ""]
        out += [f"{i}. {step}" for i, step in enumerate(d.steps, 1)]
        out += ["", "What could go wrong:", ""] + [f"- {risk.severity}: {risk.risk}" for risk in case.skeptic.risks] + [""]
    out += ["## Would not buy", "", "| Lot | Item | Why not |", "|---|---|---|"]
    out += [f"| [{c.lot.lot_id}]({c.lot.url}) | {c.lot.title.replace('|', '/')} | {why} |" for c, why in passed]
    return "\n".join(out) + "\n"


def run(cfg: dict) -> None:
    budget = cfg.get("simulation", {}).get("budget")
    if not budget:
        raise SystemExit("Set your budget in data/private.toml:\n[simulation]\nbudget = 500")
    cases = latest_reviews(cfg)
    if not cases:
        raise SystemExit("Nothing reviewed yet. Run: python -m broker find")
    note = add_live_bids(cases, cfg)
    print(note)
    chosen, passed = plan(cases, budget, cfg)
    path = config.DATA / "simulation.md"
    path.write_text(write(chosen, passed, budget, note, cfg))
    for p in chosen:
        print(f"{p.case.lot.lot_id}  up to ${p.case.decision.max_bid:,.0f}, ${p.cost:,.0f} in all, "
              f"${p.profit:,.0f} profit  {p.case.lot.title[:60]}")
    print(f"{len(chosen)} of {len(cases)} reviewed lots chosen. Read {path}")
