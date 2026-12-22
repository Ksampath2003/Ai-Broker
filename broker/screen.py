"""The scout: plain code that ranks lots so the agents spend time where value can be checked."""
from __future__ import annotations

import re

from .models import Lot

KARAT = re.compile(r"\b(10|14|18|22|24)\s*-?\s*k(?:t|arat)?\b", re.I)
SILVER = re.compile(r"\b(?:925|sterling)\b", re.I)
WEIGHT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:grams?|gr?|gm)\b", re.I)
NOT_SOLID = re.compile(r"\b(?:plated?|filled|vermeil|tone|bonded|clad)\b", re.I)
BULLION = re.compile(r"(gold|silver|platinum).{0,25}(eagle|maple|buffalo|krugerrand|bar\b)|\.999", re.I)
BRANDS = re.compile(r"rolex|omega|cartier|tiffany|david yurman|herm[eè]s|chanel|louis vuitton|gucci|judith ripka|"
                    r"john hardy|bulgari|van cleef|breitling|tag heuer|mikimoto|ferragamo|celine", re.I)
STONES = re.compile(r"\b(?:diamond|sapphire|ruby|emerald|topaz|opal|pearl|amethyst|aquamarine|garnet|tourmaline|"
                    r"gemstone|cttw|ctw|carats?)", re.I)
COIN_METAL = re.compile(r"\b(?:gold|silver|platinum)\b", re.I)
# US coins that are silver even when the listing does not say so.
SILVER_SERIES = re.compile(r"\b(?:mercury|barber|roosevelt silver)\s+dimes?\b|\bbarber\s+(?:quarters?|hal(?:f|ves))|"
                           r"\bwalking liberty\b|\b(?:morgan|peace)\s+(?:silver\s+)?dollars?\b", re.I)
GRADED = re.compile(r"\b(?:pcgs|ngc|pmg|gia|psa)\b", re.I)


def five_ounce_quarter(lot: Lot) -> bool:
    """The US Mint's 5 oz silver coins are marked "quarter dollar" but weigh about 155.5 g. A real quarter weighs under 7 g."""
    weight = WEIGHT.search(lot.text)
    return bool(re.search(r"\bquarter\b", lot.text, re.I) and weight and 150 <= float(weight[1]) <= 160)


FACE_VALUE = re.compile(r"\$\s*(\d+(?:\.\d+)?)\s+(?:total\s+)?face(?:\s+value)?\b.{0,40}\b90\s*%\s*silver", re.I | re.S)
GOLD_FIVE = re.compile(r"\$5\s+gold", re.I)
MODERN = re.compile(r"\b(?:19(?:8[4-9]|9\d)|20\d\d)\b")


def known_coin_metal(lot: Lot, spot: dict[str, float]) -> float:
    """Metal in US coins whose weight is standard, so the listing need not state it."""
    if face := FACE_VALUE.search(lot.text):
        return float(face[1]) * 0.715 * spot["silver"]      # dealers count 0.715 oz per $1 of worn 90% coins
    if GOLD_FIVE.search(lot.text) and MODERN.search(lot.text) and "commemorative" in lot.text.lower():
        dollar = 0.7734 * spot["silver"] if re.search(r"silver dollar", lot.text, re.I) else 0
        return 0.2419 * spot["gold"] + dollar
    return 0.0


def rough_metal_value(lot: Lot, spot: dict[str, float]) -> float:
    """Regex guess used only for ranking and as the no-AI baseline in experiments."""
    text = lot.text
    if lot.category.startswith("Coins") and (known := known_coin_metal(lot, spot)):
        return known
    weight = WEIGHT.search(text)
    if not weight or NOT_SOLID.search(text):
        return 0.0
    ounces = float(weight[1]) / 31.1035
    if five_ounce_quarter(lot):
        return ounces * 0.999 * spot["silver"]
    karat = KARAT.search(text)
    if karat:
        return ounces * int(karat[1]) / 24 * spot["gold"]
    return ounces * 0.925 * spot["silver"] if SILVER.search(text) else 0.0


def in_focus(lot: Lot, spot: dict[str, float]) -> bool:
    """Solid metal with a stated weight, or a gold, silver or platinum coin or bar, named as such or known to be."""
    if lot.category.startswith("Coins"):
        return bool(COIN_METAL.search(lot.text) or BULLION.search(lot.text) or SILVER_SERIES.search(lot.text)
                    or five_ounce_quarter(lot))
    return rough_metal_value(lot, spot) > 0


def score(lot: Lot, spot: dict[str, float], focused: bool = False) -> float:
    points = min(rough_metal_value(lot, spot) / 20, 60)
    points += 25 * bool(BULLION.search(lot.text) or five_ounce_quarter(lot))
    # In focus, plain metal comes before pieces whose stones cannot be priced yet, and a brand adds nothing.
    points += 20 * (not STONES.search(lot.text)) if focused else 35 * bool(BRANDS.search(lot.text))
    points += 15 * bool(GRADED.search(lot.text))
    return points


def shortlist(lots: list[Lot], spot: dict[str, float], limit: int, focused: bool = False,
              max_metal: float = float("inf")) -> list[Lot]:
    """max_metal drops lots holding more metal than your budget could buy at a sensible price."""
    if focused:
        lots = [lot for lot in lots if in_focus(lot, spot)]
    lots = [lot for lot in lots if rough_metal_value(lot, spot) <= max_metal]
    ranked = sorted(lots, key=lambda lot: score(lot, spot, focused), reverse=True)
    return [lot for lot in ranked if score(lot, spot, focused) > 0][:limit]
