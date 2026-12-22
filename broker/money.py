"""All the arithmetic. No AI here, so the same evidence always gives the same answer."""
from __future__ import annotations

import math
from statistics import quantiles

from .models import Case, Decision, Lot

GRAMS_PER_TROY_OUNCE = 31.1035
GRAMS_PER_CARAT = 0.2
PLACES = {"metal": "a gold or silver buyer", "ebay": "eBay", "facebook": "Facebook Marketplace"}
PRECIOUS = ("gold", "silver", "platinum")


# eBay final value fees for sellers without a store, read from ebay.com/help (id=4822) on 2026-12-22.
def ebay_fee(price: float, kind: str, buyer_tax_rate: float) -> float:
    total = price * (1 + buyer_tax_rate)
    if kind in ("metal_jewelry", "gemstone_jewelry", "loose_stone"):
        fee = total * (0.15 if total <= 5000 else 0.09)
    elif kind == "designer":
        fee = total * (0.15 if total <= 2000 else 0.09)
    elif kind == "watch":
        fee = 0.15 * min(total, 1000) + 0.065 * max(0, min(total, 7500) - 1000) + 0.03 * max(0, total - 7500)
    else:
        rate = 0.1325 if kind in ("coin_bullion", "memorabilia") else 0.136
        fee = rate * min(total, 7500) + 0.0235 * max(0, total - 7500)
    return fee + (0.40 if total > 10 else 0.30)


def percentile(values: list[float], pct: float) -> float:
    if len(values) == 1:
        return values[0]
    return quantiles(values, n=100, method="inclusive")[int(pct) - 1]


def terms(lot: Lot, cfg: dict) -> tuple[float, float]:
    """The lot's own buyer's premium and shipping, or the defaults when it does not state them."""
    costs = cfg["costs"]
    return (costs["default_premium_pct"] if lot.premium_pct is None else lot.premium_pct,
            costs["inbound_shipping"] if lot.shipping is None else lot.shipping)


def total_cost(bid: float, premium_pct: float, shipping: float, cfg: dict) -> float:
    return bid * (1 + premium_pct / 100) * (1 + cfg["costs"]["purchase_tax_rate"]) + shipping


def most_metal(budget: float, cfg: dict) -> float:
    """The largest metal value whose full bid limit would still fit the budget."""
    return budget * (1 + cfg["target"]["min_roi"]) / cfg["pricing"]["melt_payout"]


def max_bid(net: float, premium_pct: float, shipping: float, cfg: dict) -> float:
    """Highest bid that still leaves the target profit after premium, tax and shipping."""
    spend = min(net / (1 + cfg["target"]["min_roi"]), net - cfg["target"]["min_profit"])
    bid = (spend - shipping) / ((1 + premium_pct / 100) * (1 + cfg["costs"]["purchase_tax_rate"]))
    return max(0, math.floor(bid))


def metal_value(case: Case) -> tuple[float | None, str]:
    f = case.facts
    if f.metal not in PRECIOUS:
        return None, "No precious metal is stated."
    if not f.solid_metal:
        return None, f"The {f.metal} is not solid, so it has no useful metal value."
    if not f.purity or not f.weight_g:
        return None, "Purity or weight is missing, so metal value cannot be worked out."
    if not f.weight_mostly_metal:
        return None, "Much of the stated weight is not metal, so it cannot be used for metal value."
    grams, note = f.weight_g, ""
    if f.stone_carats:
        stones = f.stone_carats * GRAMS_PER_CARAT
        grams, note = max(0, grams - stones), f" (after taking off {stones:.2f} g of stones)"
    value = grams / GRAMS_PER_TROY_OUNCE * f.purity * case.spot[f.metal]
    return value, (f"{grams:.2f} g{note} x {f.purity:g} purity x ${case.spot[f.metal]:,.2f}/oz {f.metal} "
                   f"/ {GRAMS_PER_TROY_OUNCE} g per oz = ${value:,.0f}")


def decide(case: Case, cfg: dict) -> Decision:
    f, s, lot = case.facts, case.skeptic, case.lot
    p, c = cfg["pricing"], cfg["costs"]
    steps: list[str] = []

    metal, how = metal_value(case)
    steps.append(f"Metal value: {how}")
    if metal and not s.trust_metal_value:
        steps.append("The skeptic does not trust the stated metal content, so metal value is not used.")

    # Resale value from comparables that survived the skeptic. "Loose" matches never set a price.
    rejected = {v.index for v in s.comp_verdicts if not v.keep}
    kept = [comp for i, comp in enumerate(case.research.comps) if i not in rejected and comp.same_item != "loose"]
    factor = {"sold": p["sold_factor"], "asking": p["asking_factor"], "retail": p["retail_factor"]}
    resale = None
    if kept:
        adjusted = [comp.price_usd * factor[comp.kind] for comp in kept]
        low = percentile(adjusted, p["resale_percentile"])
        resale = low * (1 - s.haircut)
        steps.append("Comparables used, after discounting asking and retail prices: "
                     + ", ".join(f"${v:,.0f}" for v in sorted(adjusted)))
        steps.append(f"Low-end price ${low:,.0f}, cut {s.haircut:.0%} for risk = ${resale:,.0f} expected eBay price.")
    else:
        steps.append("No comparable survived checking, so there is no eBay price estimate.")
    sold = sum(comp.kind == "sold" for comp in kept)
    comp_grade = "strong" if sold >= 3 else "medium" if sold >= 1 or len(kept) >= 3 else "weak"

    routes = []
    if resale and comp_grade != "weak":
        fee = ebay_fee(resale, f.kind, c["buyer_tax_rate"])
        net = resale - fee - c["outbound_shipping"]
        steps.append(f"Sell on eBay: ${resale:,.0f} - ${fee:,.0f} fees - ${c['outbound_shipping']:,.0f} shipping "
                     f"= ${net:,.0f} in hand.")
        routes.append((net, "ebay", comp_grade))
        if f.kind == "coin_bullion":
            steps.append("Facebook Marketplace is left out: its rules are reported to ban selling coins.")
        else:
            local = resale * p["local_factor"]
            steps.append(f"Sell on Facebook Marketplace: ${resale:,.0f} x {p['local_factor']:.0%} for a local buyer, with "
                         f"no fee or shipping on pickup = ${local:,.0f} in hand.")
            routes.append((local, "facebook", comp_grade))
    elif resale:
        steps.append("Too few good comparables to rely on an eBay or Facebook Marketplace price.")
    if metal and s.trust_metal_value:
        net = metal * p["melt_payout"] - c["outbound_shipping"]
        steps.append(f"Sell to a gold or silver buyer: ${metal:,.0f} x {p['melt_payout']:.0%} payout - ${c['outbound_shipping']:,.0f} "
                     f"shipping = ${net:,.0f} in hand.")
        routes.append((net, "metal", "strong"))

    base = dict(metal_value=metal, resale_price=resale, steps=steps)
    if s.fatal:
        steps.append(f"Stopped by the skeptic: {s.fatal_reason or 'fatal risk'}")
        return Decision(verdict="AVOID", evidence="weak", **base)
    if not routes:
        return Decision(verdict="NOT_ENOUGH_EVIDENCE", evidence="weak", **base)

    net, route, evidence = max(routes)
    base["options"] = {place: round(money, 2) for money, place, _ in routes}
    steps.append(f"Best place to sell: {PLACES[route]}.")
    premium, shipping = terms(lot, cfg)
    bid = max_bid(net, premium, shipping, cfg)
    t = cfg["target"]
    steps.append(f"Highest sensible bid: leaves at least {t['min_roi']:.0%} and ${t['min_profit']:.0f} profit after "
                 f"the {premium:g}% buyer's premium, {c['purchase_tax_rate']:.0%} tax and ${shipping:,.0f} shipping "
                 f"= ${bid:,.0f}.")
    # A metal-only limit is a floor. With stones, a brand or a collectible coin left unpriced, a bid above that
    # floor does not show the lot is overpriced, only that we cannot tell.
    extras = f.stone_origin in ("natural", "lab", "unstated") or bool(f.brand) or f.kind in (
        "gemstone_jewelry", "watch", "designer", "coin_bullion")
    metal_only = extras and [r[1] for r in routes] == ["metal"]
    if metal_only:
        steps.append("This limit counts the metal only. Stones, brand and collector value could not be priced, so the "
                     "item may be worth more.")
    over = "NOT_ENOUGH_EVIDENCE" if metal_only else "FAIR_OR_OVERPRICED"
    if bid < max(1, lot.starting_bid or 1):
        verdict = over
        steps.append(f"The opening bid of ${lot.starting_bid or 1:,.0f} is already over the limit.")
    elif lot.current_bid is None:
        verdict = "UNDERVALUED_BELOW"
        steps.append("The current bid is unknown, so this is a price limit, not a buy signal.")
    elif lot.current_bid < bid:
        verdict = "UNDERVALUED"
        steps.append(f"Current bid ${lot.current_bid:,.0f} is under the limit.")
    else:
        verdict = over
        steps.append(f"Current bid ${lot.current_bid:,.0f} is at or over the limit.")
    return Decision(verdict=verdict, evidence=evidence, max_bid=bid, route=route, net_after_selling=net,
                    metal_only=metal_only, **base)
