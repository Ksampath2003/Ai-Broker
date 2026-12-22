"""Writes the explanation. It only restates the recorded Case, so it cannot invent a reason."""
from __future__ import annotations

from .models import Case

HEADLINE = {
    "UNDERVALUED": "Undervalued at the current bid. Limit ${bid:,.0f}.",
    "UNDERVALUED_BELOW": "Undervalued if you can win it for ${bid:,.0f} or less.",
    "FAIR_OR_OVERPRICED": "Not undervalued.",
    "NOT_ENOUGH_EVIDENCE": "Not enough evidence to say.",
    "AVOID": "Avoid.",
}


def headline(case: Case) -> str:
    d = case.decision
    text = HEADLINE[d.verdict].format(bid=d.max_bid or 0)
    return f"{text} Counts the metal only." if d.metal_only and d.verdict.startswith("UNDERVALUED") else text


def explain(case: Case) -> str:
    lot, f, r, s, d = case.lot, case.facts, case.research, case.skeptic, case.decision
    out = [f"## {lot.title}", "", f"**{headline(case)}** Evidence: {d.evidence}.",
           f"[Lot {lot.lot_id}]({lot.url}), {lot.category or 'no category'}, closes {lot.end_time or 'unknown'}", "",
           "### What the listing says", "", f.what_it_is, ""]
    out += [f'- {q.field}: "{q.quote}"' for q in f.quotes]
    if f.weight_basis == "standard_spec":
        out.append(f"- Weight {f.weight_g} g is the official specification for this coin or bar, not a listing claim.")
    out += [f"- Warning: {flag}" for flag in f.red_flags]
    out += [f"- Not stated: {gap}" for gap in f.missing]
    out += [f"- Thrown out by a check: {x}" for x in case.dropped_facts]

    out += ["", "### What similar items go for", ""]
    verdicts = {v.index: v for v in s.comp_verdicts}
    if r.comps:
        out += ["| Price | Type | Match | Used? | Item | Why |", "|---|---|---|---|---|---|"]
        for i, comp in enumerate(r.comps):
            v = verdicts.get(i)
            used = "no" if (v and not v.keep) or comp.same_item == "loose" else "yes"
            why = (v.reason if v else comp.differences).replace("|", "/")
            title = comp.title.replace("|", "/")
            out.append(f"| ${comp.price_usd:,.2f} | {comp.kind} | {comp.same_item} | {used} | [{title}]({comp.url}) | {why} |")
    else:
        out.append("No usable comparable was found.")
    out += ["", f"Search notes: {r.notes}"]
    out += [f"- Thrown out by a check: {x}" for x in case.dropped_comps]

    out += ["", "### What could go wrong", ""]
    out += [f"- {x.severity}: {x.risk} (from: {x.based_on})" for x in s.risks]
    out.append(f"- Risk cut of {s.haircut:.0%}: {s.haircut_reason}")
    out += ["", "### The math", ""] + [f"{i}. {step}" for i, step in enumerate(d.steps, 1)]
    return "\n".join(out) + "\n"


def metals_line(metals: dict) -> str:
    prices = ", ".join(f"{metal} ${price:,.2f}" for metal, price in metals["usd_per_troy_ounce"].items())
    return " ".join([f"Metal prices per troy ounce: {prices}, from {' and '.join(metals['sources'])}.", *metals["notes"]])


def summary(cases: list[Case], metals: dict) -> str:
    order = ["UNDERVALUED", "UNDERVALUED_BELOW", "FAIR_OR_OVERPRICED", "NOT_ENOUGH_EVIDENCE", "AVOID"]
    ranked = sorted(cases, key=lambda c: (order.index(c.decision.verdict), -(c.decision.max_bid or 0)))
    out = ["# Lots reviewed", "", metals_line(metals), "", "| Lot | Item | Verdict | Highest bid | Evidence |", "|---|---|---|---|---|"]
    for case in ranked:
        d = case.decision
        bid = f"${d.max_bid:,.0f}" if d.max_bid else "-"
        title = case.lot.title.replace("|", "/")
        out.append(f"| [{case.lot.lot_id}]({case.lot.url}) | {title} | {headline(case)} | {bid} | {d.evidence} |")
    return "\n".join(out) + "\n\n" + "\n".join(explain(c) for c in ranked)
