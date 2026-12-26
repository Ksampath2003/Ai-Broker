"""Works out exactly which bar or coin a lot is, so it can be priced at a real buyer's bid for that same product.

Plain rules, no AI. When a listing leaves the maker, size or number of pieces unclear, the lot is set aside with the
reason instead of being guessed at.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Lot


@dataclass
class Match:
    slug: str                   # the buyer's product
    metal: str
    ounces: float               # fine metal in one unit
    units: float                # how many units the buyer would be sent
    what: str                   # plain words
    condition: str = ""         # which of the buyer's conditions to price at. Empty means the lowest one with a bid
    collectible: bool = False   # sold as a collectible coin, which costs a higher selling fee
    confirm: list[str] = field(default_factory=list)    # what to settle before buying

    @property
    def kind(self) -> str:
        """What it is without the count, such as "Barber quarters". Past sales are compared kind by kind."""
        return self.what.split("× ")[-1].split(",")[0]


@dataclass
class Skip:
    why: str


NOT_METAL = re.compile(r"\b(?:replica|cop(?:y|ies)|plated|gold[- ]?tone|layered|copper|gold ?backs?|(?:silver|gold) certificate|bank ?note|"
                       r"federal reserve|key ?chain|money clip|flakes|stamp|panel|bezel|brass|tokens?|medals?|"
                       r"card display|jewelry|necklace|serving)\b", re.I)
DAMAGED = re.compile(r"\b(?:holed|damaged|bent|off[- ]center|error)\b", re.I)
MIXED = re.compile(r"\b(?:proof sets?|mint sets?|coin sets?|collection|album|assorted world|foreign|mixed (?:silver|lot)|"
                   r"years of silver)\b", re.I)
KINDS = [r"eagles?\b", r"morgans?\b", r"peace\b", r"eisenhower|\bike\b", r"hal(?:f|ves)\b", r"quarters?\b", r"dimes?\b", r"nickels?\b",
         r"cents?\b|penn(?:y|ies)\b"]
FOREIGN = re.compile(r"\b(?:canad\w*|hungar\w*|mexic\w*|british|great britain|francs?|forint|pesos?|euros?|yuan|austral\w*)\b", re.I)
SLAB = re.compile(r"\b(NGC|PCGS)\b(?:.{0,40}?\b(MS|PR|PF|AU|XF|EF|VF)[ -]?(\d\d))?", re.I)
OTHER_SLAB = re.compile(r"\b(?:ANACS|IGC|ICG|SEGS|National Numismatic Certification|NNC)\b", re.I)
NUMBERS = {"pair": 2, "two": 2, "three": 3, "trio": 3, "four": 4, "five": 5, "six": 6, "ten": 10}
ACCREDITED = r"pamp|valcambi|perth mint|credit suisse|argor|heraeus|royal canadian|royal mint|johnson matthey|engelhard|rand refinery|igr"

GOLD_BARS = {1: ("1-gram-gold-bar-9999-fine-accredited-brand000095", "1-gram-gold-bar-accredited-brands-uncarded-9999-fine000184"),
             2.5: ("25-gram-gold-bar-9999-fine-accredited-brands-in-carded-assay000096", "25-gram-gold-bar-accredited-brands-uncarded-9999-fine000183"),
             5: ("5-gram-gold-bar-9999-fine-accredited-brands-in-carded-assay000097", "5-gram-gold-bar-accredited-brands-uncarded-9999-fine000182"),
             10: ("10-gram-gold-bar-9999-fine-accredited-brands-in-carded-assay000098", None),
             20: ("20-gram-gold-bar-9999-fine-accredited-brands-in-carded-assay000099", None)}
GRAM_BARS = {metal: {size: f"{str(size).replace('.', '')}-gram-{metal}-bar-{rest}" for size, rest in sizes.items()} for metal, sizes in {
    "platinum": {1: "9995-fine000193", 2.5: "9995-fine-accredited-brands-sealed-in-carded-assay000192",
                 5: "9995-fine-accredited-brands-sealed-in-carded-assay000191", 10: "9995-uncarded-fine-accredited-brands000190",
                 20: "9995-fine-accredited-brands-sealed-in-carded-assay000189", 50: "9995-fine-accredited-brands-sealed-in-carded-assay000188",
                 100: "9995-fine-accredited-brands-sealed-in-carded-assay000187"},
    "palladium": {1: "9995-fine-accredited-brands-sealed-in-carded-assay000200", 2.5: "9995-fine-accredited-brands-sealed-in-carded-assay000199",
                  5: "9995-fine-accredited-brands-sealed-in-carded-assay000198", 10: "9995-fine-accredited-brands-sealed-in-carded-assay000197",
                  20: "9995-fine-accredited-brands-sealed-in-carded-assay000196", 50: "9995-fine-accredited-brands-sealed-in-carded-assay000195",
                  100: "9995-fine-accredited-brands-sealed-in-carded-assay000194"}}.items()}
# One-ounce bars from accredited makers: (in a sealed card, loose)
OUNCE_BARS = {"gold": ("1-oz-gold-bar-9999-fine-sealed-in-carded-assay-accredited-brands-pure-priority0125", "1-oz-gold-bar-accredited-brands-uncarded-9999-fine000177"),
              "platinum": ("1-oz-Platinum-bar-9995-fine-accredited-brands-in-carded-assay000193", "1-oz-platinum-bar-accredited-brands-uncarded-9999-fine000185"),
              "palladium": ("1-oz-palladium-bar-9999-fine-accredited-brands000194", None)}
# Platinum and palladium coins by design and size in ounces
WHITE_COINS = {
    ("platinum", "eagle"): {1: "1-oz-american-Platinum-eagle-9995-fine-coin-random-date000219", .5: "12-oz-Platinum-american-eagle-50-9995-coin-random-date000220",
                            .25: "14-oz-american-Platinum-eagle-25-9995-fine-coin-random-date000221", .1: "110-oz-american-Platinum-eagle-10-9995-fine-coin-random-date000222"},
    ("platinum", "britannia"): {1: "1-oz-uk-platinum-britannia-9995-fine-coin-random-date000303", .25: "14-oz-uk-platinum-britannia-9995-fine-coin-random-date000305",
                                .1: "110-oz-uk-platinum-britannia-9995-fine-coin-random-date000306"},
    ("platinum", "maple"): {1: "1-oz-canadian-Platinum-maple-leaf-9995-fine-random-year000394", .5: "12-oz-canadian-platinum-maple-leaf-sealed-in-plastic-9995-fine-random-date000324",
                            .25: "14-oz-canadian-platinum-maple-leaf-sealed-in-plastic-9995-fine-random-date000325", .1: "110-oz-canadian-platinum-maple-leaf-sealed-in-plastic-9995-fine-random-date000326"},
    ("platinum", "koala"): {1: "1-oz-australian-Platinum-koala-9995-fine-random-date000594", .5: "12-oz-australian-Platinum-koala-9995-fine-random-date000595",
                            .25: "14-oz-australian-Platinum-koala-9995-fine-random-date000596", .1: "110-australian-Platinum-koala-9995-fine-random-date000597"},
    ("platinum", "philharmonic"): {1: "1-oz-platinum-philharmonic-9995-fine-coin-random-date000085"},
    ("palladium", "eagle"): {1: "1-oz-american-palladium-eagle-25-9999-fine-random-date000218"},
    ("palladium", "maple"): {1: "1-oz-canadian-palladium-maple-leaf-9995-fine-random-year000393"}}
FACES = {"$100": 1, "$50": .5, "$25": .25, "$10": .1}      # American Platinum Eagles
# US gold coins from before 1933: (raw, NGC, PCGS, fine ounces)
OLD_GOLD = {
    "2.5 indian": ("25-indian-head-gold-quarter-eagle000113", "25-indian-gold-quarter-eagle-ngc-generic-date000048", "25-indian-gold-quarter-eagle-pcgs-generic-date000047", 0.12094),
    "2.5 liberty": ("25-liberty-head-gold-quarter-eagle000112", "25-liberty-gold-quarter-eagle-ngc-generic-date000050", "25-liberty-gold-quarter-eagle-pcgs-generic-date000049", 0.12094),
    "5 indian": ("5-indian-head-gold-half-eagle000109", "5-indian-gold-half-eagle-ngc-generic-date000044", "5-indian-gold-half-eagle-pcgs-generic-date000043", 0.24187),
    "5 liberty": ("5-liberty-head-gold-half-eagle000110", "5-liberty-gold-half-eagle-ngc-generic-date000046", "5-liberty-gold-half-eagle-pcgs-generic-date000045", 0.24187),
    "10 indian": ("10-indian-head-gold-eagle000107", "10-indian-gold-eagle-ngc-generic-date000038", "10-indian-gold-eagle-pcgs-generic-date000037", 0.48375),
    "10 liberty": ("10-liberty-head-gold-eagle000108", "10-liberty-gold-eagle-ngc-generic-date000042", "10-liberty-gold-eagle-pcgs-generic-date000041", 0.48375),
    "20 liberty": ("20-liberty-head-double-eagle000106", "20-liberty-double-eagle-ngc-generic-date000036", "20-liberty-double-eagle-pcgs-generic-date000035", 0.9675),
    "20 saint": ("20-saint-gaudens-double-eagle000105", "20-st-gaudens-double-eagle-ngc-generic-date000040", "20-st-gaudens-double-eagle-pcgs-generic-date000039", 0.9675)}
MORGAN = {"raw": "18781904-morgan-silver-dollar000102", "ngc": "ngc-certified-morgan-silver-dollar-18781904000188",
          "pcgs": "pcgs-certified-morgan-silver-dollar-18781904000187", "raw1921": "1921-morgan-silver-dollar000103",
          "pcgs1921": "pcgs-certified-morgan-silver-dollar-1921000189"}
FACE_90 = "90-mixed-denominations-halves-quarters-dimes000228"
# Which years of each US coin are 90% silver, and its face value.
SILVER_90 = [(r"walking liberty (?:silver )?half|walking liberty(?! silver (?:round|bar))", 0.5, 1916, 1947, "Walking Liberty half dollars"),
             (r"franklin (?:silver )?hal(?:f|ves)", 0.5, 1948, 1963, "Franklin half dollars"),
             (r"barber (?:silver )?hal(?:f|ves)", 0.5, 1892, 1915, "Barber half dollars"),
             (r"kennedy (?:silver )?hal(?:f|ves)", 0.5, 1964, 1964, "1964 Kennedy half dollars"),
             (r"barber (?:silver )?quarters?", 0.25, 1892, 1916, "Barber quarters"),
             (r"washington (?:silver )?quarters?", 0.25, 1932, 1964, "Washington quarters"),
             (r"barber (?:silver )?dimes?", 0.10, 1892, 1916, "Barber dimes"),
             (r"mercury (?:silver )?dimes?", 0.10, 1916, 1945, "Mercury dimes"),
             (r"roosevelt (?:silver )?dimes?", 0.10, 1946, 1964, "Roosevelt dimes")]


def maker_name(name: str) -> str:
    return name.upper() if len(name) < 5 else name.title()


def count(title: str) -> int | None:
    """How many pieces the title promises. None when it is plural without a number."""
    t = re.sub(r"\b\d+(?:\.\d+)?\s*(?:st|nd|rd|th)\b", " ", title)
    for pattern in (r"^\s*\*\s*(\d{1,3})\s*\*", r"\(\s*(?:lot of )?(\d{1,3})\s*\)", r"\b(?:lot|set|group lot|group|bag|roll|tube|pack) of (\d{1,3})\b",
                    r"^\s*(?:nice |great )?(\d{1,3})\s*[-–x]?\s+(?!(?:fine mint|oz|ounce|troy|gram|grams|gr|g|kilo|dollar|pesos?|cents?)\b)[A-Za-z(]",
                    r"\b(\d{1,3})\s+(?:coins|pieces|bars|assorted|diff)"):
        if found := re.search(pattern, t, re.I):
            return int(found[1])
    if found := re.search(r"\b(?:lot|set|group) of (\w+)\b|^\W*(pair|trio|two|three|four|five|six|ten)\b", t, re.I):
        if number := NUMBERS.get((found[1] or found[2]).lower()):
            return number
    plural = re.search(r"\b(?:dollars|halves|quarters|dimes|eagles|bars|rounds|coins|morgans|nickels|pieces)\b", t, re.I)
    unnumbered = re.search(r"\b(?:lot|group|bag|roll|tube|mixed dates?)\b", t, re.I)
    dates = re.search(r"\b(?:18|19|20)\d\d\b.{0,8}?(?:&|and|,|/)\s*(?:18|19|20)\d\d\b|P-D-S", t)
    return None if plural or unnumbered or dates else 1


def years(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"\b(1[789]\d\d|20[0-3]\d)(?:-?[A-Z]{1,2})?\b", text)]


def grams(text: str) -> float | None:
    found = re.search(r"(?<![\d/])(\d*\.?\d+)\s*-?\s*(?:grams?|gr|g)\b", text, re.I)
    if found:
        return float(found[1])
    return 0.5 if re.search(r"\bhalf gram\b", text, re.I) else None


def identify(lot: Lot) -> Match | Skip:
    title, text = lot.title, lot.text
    if found := NOT_METAL.search(title):
        return Skip(f"Not a plain bar or coin (the title says “{found[0]}”).")
    if found := DAMAGED.search(title):
        return Skip(f"The title says “{found[0]}”, which the buyer's price does not cover.")
    if found := MIXED.search(title):
        return Skip(f"A mixed lot (“{found[0]}”), so there is no single product to price.")
    units, slab = count(title), SLAB.search(title)
    grade = f"{slab[2].upper()}{slab[3]}" if slab and slab[2] else ""
    answer = bars(title, text, units) or gold_coins(title, units, slab) or silver_coins(title, text, units, slab, grade)
    if answer is None:
        return Skip("No buyer product matches this item.")
    if isinstance(answer, Match):
        if found := OTHER_SLAB.search(title):
            answer.confirm.append(f"Its holder is from {found[0]}, so it is priced as a loose coin in the lowest condition.")
        if re.search(r"colou?rized", title, re.I):
            return Skip("Colorized, which the buyer's price does not cover.")
    return answer


def bars(title: str, text: str, units: int | None) -> Match | Skip | None:
    low = title.lower()
    metal = next((m for m in ("platinum", "palladium", "silver", "gold") if re.search(rf"\b{m}\b", low)), None)
    if "golden eagle" in low or "silver bar" in low:
        metal = "silver"
    is_bar = bool(re.search(r"\b(?:bars?|bullion|ingot|rounds?)\b", low)) or (grams(title) and metal)
    if not is_bar or "coin" in low or "dollar" in low or re.search(r"american (?:silver |gold )?(?:eagle|buffalo)", low):
        return None
    if metal is None:
        metal = "silver" if "silver" in text.lower() else None
    if metal is None:
        return Skip("The listing does not say which metal it is.")
    if units is None:
        return Skip("The number of pieces is not stated.")
    round_ = bool(re.search(r"\brounds?\b", low))
    maker = re.search(ACCREDITED, text, re.I)
    if size := grams(title):
        if metal == "silver":
            return Skip("Too small a silver bar for the buyer to have a price.")
        if round_:
            return Skip("A small gold round, which no listed buyer product covers.")
        name = f"{size:g} gram {metal} bar"
        if not maker:
            return Skip(f"A {name}, but the maker is not named and the buyer only takes accredited brands.")
        each = size / 31.1035
        if metal == "gold":
            if size == 0.5 and "igr" in text.lower():
                return Match("12-gram-igr-gold-bar-sealed-in-carded-assay-9999-fine000580", "gold", each, units, f"{units} × IGR {name}")
            if size not in GOLD_BARS:
                return Skip(f"No buyer product for a {name}.")
            carded, loose = GOLD_BARS[size]
            sealed = re.search(r"\b(?:card|carded|assay|sealed)\b", text, re.I)
            if not sealed and not loose:
                return Skip(f"A {name} without its sealed card, which has no listed price.")
            return Match(carded if sealed else loose, "gold", each, units,
                         f"{units} × {maker_name(maker[0])} {name}, {'in its sealed card' if sealed else 'priced as loose'}")
        table = GRAM_BARS[metal]
        if size not in table:
            return Skip(f"No buyer product for a {name}.")
        notes = [] if re.search(r"\b(?:card|carded|assay|sealed)\b", text, re.I) else ["Ask the seller whether it is still in its sealed card. The buyer's price is for a carded bar."]
        return Match(table[size], metal, each, units, f"{units} × {maker_name(maker[0])} {name}", confirm=notes)
    size = re.search(r"(?<![\d/.])(\d+(?:\.\d+)?|\d/\d+)(?:th)?\s*(?:troy\s*)?(?:oz|ounces?)\b", text, re.I)
    if not size:
        return Skip("The size is not stated.")
    ounces = float(size[1]) if "/" not in size[1] else int(size[1].split("/")[0]) / int(size[1].split("/")[1])
    if metal != "silver" and ounces == 1 and not round_ and maker:
        sealed = re.search(r"\b(?:card|carded|assay|sealed)\b", text, re.I)
        carded, loose = OUNCE_BARS[metal]
        return Match(carded if sealed or not loose else loose, metal, 1, units, f"{units} × {maker_name(maker[0])} 1 oz {metal} bar{'' if sealed or not loose else ', priced as loose'}")
    if metal != "silver":
        return Skip(f"A {ounces:g} oz {metal} {'round' if round_ else 'bar'} with no matching buyer product.")
    brand = "engelhard" if "engelhard" in low else "rcm" if "royal canadian" in low else "perth" if "perth" in low else ""
    name = f"{units} × {ounces:g} oz silver {'round' if round_ else 'bar'}"
    if round_:
        if ounces != 1:
            return Skip("A silver round in a size the buyer has no price for.")
        return Match("1-oz-silver-round-999-fine-elemetalopmjm-bullionprovident0213", "silver", 1, units, name,
                     confirm=["Ask the buyer whether it takes this maker. Its price is for a short list of brands."])
    exact = {(1, "engelhard"): "1-oz-engelhard-silver-bar000521", (1, "perth"): "1-oz-silver-bar-ira-eligible-999-fine-secondary-market-000094",
             (10, "engelhard"): "10-oz-silver-engelhard-bar-varied-design000520", (10, "rcm"): "10-oz-royal-canadian-mint-silver-bar-999-fine-sealed000016",
             (100, "engelhard"): "100-oz-engelhard-silver-bar-999-fine000020", (100, "rcm"): "100-oz-royal-canadian-mint-silver-bar-999-fine000017"}
    if slug := exact.get((ounces, brand)):
        label = {"engelhard": "Engelhard", "rcm": "Royal Canadian Mint", "perth": "Perth Mint"}[brand]
        notes = [] if "bar" in low else ["The listing says “bullion”, not “bar”. Check the photos, because the buyer's price is for the bar."]
        return Match(slug, "silver", ounces, units, f"{units} × {label} {ounces:g} oz silver bar", confirm=notes)
    plain = {1: "1-oz-silver-bar-999-fine-elemetalopmjm-bullionsd-bullion0051", 5: "5-oz-silver-bar-999-fine-elemetalopmjm-bullionsd-bullion0212",
             10: "10-oz-silver-bar-999-fine-elemetalopmjm-bullionsd-bullion0050", 100: "100-oz-silver-bar-999-fine-elemetalopmjm-bullionsd-bullion0049"}
    if ounces not in plain:
        return Skip(f"No buyer product for a {ounces:g} oz silver bar.")
    return Match(plain[ounces], "silver", ounces, units, name,
                 confirm=["Ask the buyer whether it takes this maker. Its price is for a short list of brands."])


def gold_coins(title: str, units: int | None, slab: re.Match | None) -> Match | Skip | None:
    low = title.lower()
    for (metal, design), sizes in WHITE_COINS.items():
        if metal not in low or design not in low or (design == "eagle" and "american" not in low and "pure" not in low):
            continue
        size = re.search(r"(?<![\d/.])(1/10|1/4|1/2|1)\s*-?\s*(?:oz|ounce)", low)
        ounces = (1 / int(size[1][2:]) if "/" in size[1] else 1) if size else next(
            (ounce for face, ounce in FACES.items() if design == "eagle" and metal == "platinum" and re.search(re.escape(face) + r"\b", low)), None)
        if ounces not in sizes:
            return Skip(f"A {metal} coin in a size the buyer has no price for, or with no size stated.")
        name = {1: "1", .5: "1/2", .25: "1/4", .1: "1/10"}[ounces]
        return Match(sizes[ounces], metal, ounces, units or 1, f"{units or 1} × {name} oz {design.title()} {metal} coin")
    if "gold" not in low:
        return None
    if re.search(r"american (?:gold )?(?:eagle|buffalo)", low):
        proof = "proof" in low
        if "buffalo" in low:
            return Skip("A proof Gold Buffalo, which needs its own collectible price.") if proof else Match(
                "1-oz-american-buffalo-24k-gold-9999-50-coin-random-date000005", "gold", 1, units or 1, f"{units or 1} × 1 oz American Gold Buffalo")
        for test, ounces, plain, proof_slug, size in (
                (r"1/10|\$5\b", .1, "110th-oz-american-gold-eagle-random-date000002", "110-oz-proof-american-gold-eagle-incomplete-in-capsule000547", "1/10 oz"),
                (r"1/4|\$10\b", .25, "14-oz-american-gold-eagle-25-coin-random-date000004", "14-oz-proof-american-gold-eagle-incomplete-in-capsule000546", "1/4 oz"),
                (r"1/2|\$25\b", .5, "12-oz-american-gold-eagle-25-gold-coin-random-date000006", "12-oz-proof-american-gold-eagle-incomplete-in-capsule000545", "1/2 oz"),
                (r"\b1 (?:oz|ounce)|one ounce|\$50\b", 1, "american-gold-eagle-1oz-bu-varied-year000207", "1-oz-proof-american-gold-eagle-incomplete-capsule-only000537", "1 oz")):
            if re.search(test, low):
                return Match(proof_slug if proof else plain, "gold", ounces, units or 1, f"{units or 1} × {size} American Gold Eagle{', proof' if proof else ''}")
        return Skip("A Gold Eagle without a stated size.")
    face = re.search(r"\$\s?(2\.50?|2 1/2|5|10|20)\b", low)
    kind = "saint" if re.search(r"saint|st\.? gaudens", low) else "indian" if "indian" in low else "liberty" if "liberty" in low else None
    if face and kind:
        key = f"{'2.5' if face[1].startswith('2') and face[1] != '20' else face[1]} {kind}"
        if key in OLD_GOLD:
            raw, ngc, pcgs, ounces = OLD_GOLD[key]
            graded = slab and slab[2]
            slug = (ngc if slab[1].upper() == "NGC" else pcgs) if graded else raw
            condition = f"{slab[2].upper()}{slab[3]}" if graded else ""
            return Match(slug, "gold", ounces, units or 1, f"{units or 1} × ${key.split()[0]} {kind.title()} gold coin{f', graded {condition} by {slab[1].upper()}' if graded else ''}",
                         condition=condition, collectible=True)
    return Skip("A gold coin with no matching buyer product.")


def silver_coins(title: str, text: str, units: int | None, slab: re.Match | None, grade: str) -> Match | Skip | None:
    low, dates = title.lower(), years(title)
    if sum(bool(re.search(kind, low)) for kind in KINDS) > 1 and not re.search(r"mixed denominations", low):
        return Skip("More than one kind of coin, so there is no single product to price.")
    if FOREIGN.search(low):
        return Skip("A foreign coin the buyer has no listed price for.")
    if re.search(r"silver eagle|american eagle.{0,30}silver|eagle silver dollar|american eagle silver", low):
        if re.search(r"eagle design|\b1/\d+\s*(?:oz|ounce)|goldback", low):
            return Skip("A look-alike of the Silver Eagle, or a small one, not the one-ounce coin.")
        if units is None:
            return Skip("The number of Silver Eagles is not clear.")
        many = f"{units} × American Silver Eagle"
        if "burnished" in low or re.search(r"\b20\d\d-?\s?w\b", low):
            return Match("american-silver-eagle-1-oz-varied-year000225", "silver", 1, units, f"{many}, collector version priced as a plain one")
        if "proof" in low:
            return Match("1-oz-proof-silver-eagle-incomplete-capsule-only000536", "silver", 1, units, f"{many}, proof")
        if re.search(r"toned|scratch|spots?\b", low):
            return Match("1-oz-american-silver-eagle-999-fine-impaired-scratched-colorized000335", "silver", 1, units, f"{many}, toned, priced as impaired")
        return Match("american-silver-eagle-1-oz-varied-year000225", "silver", 1, units, many)
    graded = bool(slab and grade)
    if "morgan" in low:
        if units is None:
            return Skip("The number of Morgan dollars is not clear.")
        if not dates or not all(1878 <= y <= 1904 or y == 1921 for y in dates):
            return Skip("The date of the Morgan dollar is missing or from the modern remake.")
        late = 1921 in dates
        slug = (MORGAN["pcgs1921"] if late and slab[1].upper() == "PCGS" else None if late else MORGAN[slab[1].lower()]) if graded else None
        if slug:
            return Match(slug, "silver", 0.7734, units, f"{units} × Morgan silver dollar, graded {grade} by {slab[1].upper()}", condition=grade, collectible=True)
        return Match(MORGAN["raw1921" if late else "raw"], "silver", 0.7734, units, f"{units} × Morgan silver dollar", collectible=True)
    if "peace" in low and "dollar" in low:
        if units is None:
            return Skip("The number of Peace dollars is not clear.")
        if any(y == 1921 or y > 1935 for y in dates):
            return Skip("A 1921 key date or modern Peace dollar, which has its own price.")
        return Match("19221935-peace-dollar000104", "silver", 0.7734, units, f"{units} × Peace silver dollar", collectible=True)
    if "eisenhower" in low and ("40%" in low or re.search(r"197\d-s\b.*silver", low)):
        if units is None:
            return Skip("The number of Eisenhower dollars is not clear.")
        return Match("1-fv-40-eisenhower-ike-silver-dollars000510", "silver", 0.3161, units, f"{units} × Eisenhower dollar, 40% silver")
    if re.search(r"kennedy", low) and ("40%" in low or (dates and all(1965 <= y <= 1969 for y in dates))):
        if units is None:
            return Skip("The number of Kennedy half dollars is not clear.")
        return Match("1-fv-40-silver-kennedy-half-dollars-19651969000151", "silver", 0.2958, units / 2, f"{units} × Kennedy half dollar, 40% silver")
    for pattern, face, first, last, name in SILVER_90:
        if not re.search(pattern, low):
            continue
        if dates and not all(first <= y <= last for y in dates):
            return Skip(f"Some dates fall outside the silver years for {name}.")
        if not dates and "90%" not in text and not (first < 1932 or "silver" in low or "franklin" in low):
            return Skip(f"No dates given, so the {name} may not be silver.")
        if units is None:
            return Skip(f"The number of {name} is not stated.")
        worn = ["These coins are usually worn thin, so they hold less silver than their face value suggests. Ask the buyer "
                "whether it pays its full price for them before you bid."] if name.startswith("Barber") else []
        return Match(FACE_90, "silver", 0.715, units * face, f"{units} × {name}, ${units * face:.2f} face value, 90% silver", confirm=worn)
    if found := re.search(r"90% silver (?:barber |us )?(half dollars?|halves|quarters?|dimes?)\b", low):
        face = 0.5 if found[1].startswith("hal") else 0.25 if found[1].startswith("q") else 0.10
        if units is None:
            return Skip("The number of silver coins is not stated.")
        return Match(FACE_90, "silver", 0.715, units * face, f"{units} × 90% silver {found[1]}, ${units * face:.2f} face value")
    if re.search(r"commem|olympic|constitution|korean war|uso|star-spangled|infantry|marshal|boy scouts|statue of liberty", low) and re.search(r"silver dollar|commem", low):
        if "silver dollar" not in low:
            return Skip("A commemorative that is not clearly a silver dollar.")
        if "half" in low:
            return Skip("Includes a half dollar, so it does not match the silver dollar product.")
        if units is None or not dates or not all(1983 <= y <= 2018 for y in dates):
            return Skip("A commemorative without a clear date or count.")
        return Match("1-american-modern-silver-commemorative-coin-7734-oz-random-design-loose0483", "silver", 0.7734, units,
                     f"{units} × US commemorative silver dollar, 90% silver")
    return None
