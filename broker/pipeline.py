"""Runs one lot through the agents and records everything in a Case."""
from __future__ import annotations

from .agents import identifier, researcher, skeptic
from .models import Case, Lot, Research
from .money import decide


def appraise(lot: Lot, spot: dict[str, float], cfg: dict, *, mcp_config: dict | None = None,
             mcp_tools: tuple[str, ...] = (), research: Research | None = None) -> Case:
    """Pass `research` to skip the web and test the other agents against fixed comparables."""
    case = Case(lot=lot, spot=spot)

    def log(agent: str, reply) -> None:
        case.calls.append({"agent": agent, "seconds": round(reply.seconds, 1),
                           "cost_usd": round(reply.cost_usd, 4), "tools": reply.tools_used})

    case.facts, case.dropped_facts, reply = identifier.run(lot, cfg)
    log("identifier", reply)
    if research is None:
        case.research, case.dropped_comps, reply = researcher.run(lot, case.facts, cfg, mcp_config, mcp_tools)
        log("researcher", reply)
    else:
        case.research = research
    case.skeptic, reply = skeptic.run(lot, case.facts, case.research, cfg)
    log("skeptic", reply)
    case.decision = decide(case, cfg)
    return case
