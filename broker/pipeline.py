"""Runs one lot through the agents and records everything in a Case."""
from __future__ import annotations

from . import live_bids
from .agents import identifier, researcher, skeptic
from .connectors import Access
from .models import Case, Lot, Research
from .money import decide


def add_live_bids(cases: list[Case], cfg: dict) -> str:
    """Puts today's bid and shipping on each promising lot and redoes the math. Returns a line saying how it went."""
    wanted = {c.lot.lot_id: c for c in cases if c.decision.verdict in ("UNDERVALUED", "UNDERVALUED_BELOW")}
    ids, checked, problem = list(wanted), "", None
    try:
        for start in range(0, len(ids), live_bids.MAX_LOTS):
            for row in live_bids.current_bids(ids[start:start + live_bids.MAX_LOTS]):
                if problem := row.get("error"):
                    break
                case, checked = wanted[row["lot_id"]], row["checked_at"]
                case.lot.current_bid = row["current_bid"]
                if row["shipping"] is not None:       # 0 is real: free shipping
                    case.lot.shipping = row["shipping"]
                case.decision = decide(case, cfg)
            if problem:
                break
    except live_bids.BidError as error:
        problem = error
    if problem:
        return f"Some or all current bids could not be read: {problem}"
    return f"Current bids read at {checked}. They can rise until the auction closes." if checked else "No lot needed a bid check."


def appraise(lot: Lot, spot: dict[str, float], cfg: dict, *, mcp: Access | None = None,
             research: Research | None = None) -> Case:
    """Pass `research` to skip the web and test the other agents against fixed comparables."""
    case = Case(lot=lot, spot=spot)

    def log(agent: str, reply) -> None:
        case.calls.append({"agent": agent, "seconds": round(reply.seconds, 1),
                           "cost_usd": round(reply.cost_usd, 4), "tools": reply.tools_used})

    case.facts, case.dropped_facts, reply = identifier.run(lot, cfg)
    log("identifier", reply)
    if research is None:
        case.research, case.dropped_comps, reply = researcher.run(lot, case.facts, cfg, mcp)
        log("researcher", reply)
    else:
        case.research = research
    case.skeptic, reply = skeptic.run(lot, case.facts, case.research, cfg)
    log("skeptic", reply)
    case.decision = decide(case, cfg)
    return case
