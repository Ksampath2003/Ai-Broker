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
GRADED = re.compile(r"\b(?:pcgs|ngc|pmg|gia|psa)\b", re.I)


def rough_metal_value(lot: Lot, spot: dict[str, float]) -> float:
    """Regex guess used only for ranking and as the no-AI baseline in experiments."""
    text = lot.text
    weight = WEIGHT.search(text)
    if not weight or NOT_SOLID.search(text):
        return 0.0
    ounces = float(weight[1]) / 31.1035
    karat = KARAT.search(text)
    if karat:
        return ounces * int(karat[1]) / 24 * spot["gold"]
    return ounces * 0.925 * spot["silver"] if SILVER.search(text) else 0.0


def score(lot: Lot, spot: dict[str, float]) -> float:
    points = min(rough_metal_value(lot, spot) / 20, 60)
    points += 35 * bool(BRANDS.search(lot.text)) + 25 * bool(BULLION.search(lot.text))
    points += 15 * bool(GRADED.search(lot.text))
    return points


def shortlist(lots: list[Lot], spot: dict[str, float], limit: int) -> list[Lot]:
    ranked = sorted(lots, key=lambda lot: score(lot, spot), reverse=True)
    return [lot for lot in ranked if score(lot, spot) > 0][:limit]
