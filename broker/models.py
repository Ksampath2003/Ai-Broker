"""The data passed between agents. Each agent can only hand over these shapes."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Lot(BaseModel):
    source: str
    lot_id: str
    url: str
    title: str
    description: str
    category: str = ""
    premium_pct: float | None = None
    starting_bid: float | None = None
    end_time: str = ""
    image_url: str | None = None
    # From your signed-in account (live_bids.py), bids.csv, or a site that shows its bids to everyone, such as K-BID.
    # The usauctionbrokers.com scout never fills these in, and agents never see them.
    current_bid: float | None = None
    shipping: float | None = None
    next_bid: float | None = None       # the lowest bid the site would take now
    ships: bool | None = None           # None when the site does not say

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.description}"


# ---- Agent 1: Identifier -------------------------------------------------

Kind = Literal["metal_jewelry", "gemstone_jewelry", "loose_stone", "watch", "designer",
               "coin_bullion", "art", "rug", "memorabilia", "other"]


class Quote(BaseModel):
    field: str = Field(description="Name of the fact this supports, e.g. purity, weight_g, brand")
    quote: str = Field(description="Words copied exactly from the listing")


class Facts(BaseModel):
    kind: Kind
    what_it_is: str = Field(description="One plain sentence")
    brand: str | None = None
    metal: Literal["gold", "silver", "platinum", "none", "unknown"]
    solid_metal: bool = Field(description="False for plated, filled, vermeil, bonded, clad or 'tone' items")
    purity: float | None = Field(description="Fineness 0-1: 14k=0.583, 18k=0.75, 925=0.925. Null if not stated")
    weight_g: float | None = Field(description="Total weight in grams for the whole lot. Null if not stated")
    weight_basis: Literal["stated", "standard_spec", "none"] = Field(
        description="stated: in the listing. standard_spec: a known coin or bar whose official weight you are sure of")
    weight_mostly_metal: bool = Field(description="False if stones, beads, a movement or other parts make up much of the weight")
    stone_carats: float | None = Field(description="Total stone weight in carats. Null if none or not stated")
    stone_origin: Literal["natural", "lab", "simulated", "unstated", "none"]
    quantity: int = 1
    red_flags: list[str] = Field(description="Wording that lowers value or certainty, each in plain words")
    missing: list[str] = Field(description="Facts a careful buyer needs that the listing leaves out")
    quotes: list[Quote]
    search_query: str = Field(description="Best short query to find sales of the same item")


# ---- Agent 2: Price researcher -------------------------------------------

class Comp(BaseModel):
    title: str
    price_usd: float
    kind: Literal["sold", "asking", "retail"]
    url: str
    date: str | None = None
    same_item: Literal["exact", "close", "loose"]
    differences: str = Field(description="How it differs from our lot")


class Research(BaseModel):
    comps: list[Comp]
    notes: str = Field(description="What was searched, and what could not be found")


# ---- Agent 3: Skeptic ----------------------------------------------------

class CompVerdict(BaseModel):
    index: int
    keep: bool
    reason: str


class Risk(BaseModel):
    risk: str
    severity: Literal["low", "medium", "high"]
    based_on: str = Field(description="The listing words or comparable that raise it")


class Skepticism(BaseModel):
    comp_verdicts: list[CompVerdict]
    risks: list[Risk]
    haircut: float = Field(ge=0, le=0.8, description="Share to cut from the resale price for remaining risk")
    haircut_reason: str
    trust_metal_value: bool = Field(description="False if stated purity, weight or solidity should not be relied on")
    fatal: bool = Field(description="True if this should not be bought at any price on the evidence given")
    fatal_reason: str | None = None


# ---- Decision (plain code, no AI) ----------------------------------------

Verdict = Literal["UNDERVALUED", "UNDERVALUED_BELOW", "FAIR_OR_OVERPRICED", "NOT_ENOUGH_EVIDENCE", "AVOID"]


class Decision(BaseModel):
    verdict: Verdict
    evidence: Literal["strong", "medium", "weak"]
    max_bid: float | None = None
    route: Literal["ebay", "facebook", "metal"] | None = None
    options: dict[str, float] = {}      # what each place to sell would leave in hand
    resale_price: float | None = None
    net_after_selling: float | None = None
    metal_value: float | None = None
    metal_only: bool = False   # the limit ignores stones, brand and collector value because none could be priced
    steps: list[str] = []


class Case(BaseModel):
    """Everything known about one lot: the audit trail behind the explanation."""
    lot: Lot
    facts: Facts | None = None
    dropped_facts: list[str] = []
    research: Research | None = None
    dropped_comps: list[str] = []
    skeptic: Skepticism | None = None
    decision: Decision | None = None
    spot: dict[str, float] = {}
    calls: list[dict] = []
