"""Metal prices for the math, combined from every feed that answers. Each feed is one file in databases/."""
from __future__ import annotations

import os

from databases import gold_api, metal_sentinel, metalcharts
from databases.common import ApiError

METALS = ("gold", "silver", "platinum")


def metal_spot() -> dict:
    """US dollars per troy ounce. Takes the lowest answer, so one bad feed cannot push a bid limit up."""
    answers: dict[str, dict[str, float]] = {}
    notes: list[str] = []

    def attempt(name: str, feed) -> None:
        try:
            prices = {metal: float(price or 0) for metal, price in feed().items()}
            if min(prices.values()) <= 0:
                raise ApiError(f"{name} left out a price")
            answers[name] = prices
        except ApiError as error:
            notes.append(f"{name} was not used: {error}.")

    if os.environ.get("METALCHARTS_API_KEY"):
        attempt("MetalCharts", metalcharts.prices)
    if not answers and os.environ.get("RAPIDAPI_KEY"):
        attempt("Metal Sentinel", metal_sentinel.prices)
    attempt("gold-api.com", gold_api.prices)
    if not answers:
        raise ApiError("No metal price feed answered. " + " ".join(notes))
    lowest = {metal: min(prices[metal] for prices in answers.values()) for metal in METALS}
    for metal, low in lowest.items():
        gap = max(prices[metal] for prices in answers.values()) / low - 1
        if gap > 0.02:
            notes.append(f"The feeds disagree on {metal} by {gap:.0%}; the lower price was used.")
    return {"usd_per_troy_ounce": lowest, "sources": list(answers), "notes": notes}
