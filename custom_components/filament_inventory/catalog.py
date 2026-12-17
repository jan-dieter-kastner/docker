"""Build a barcode index and a searchable product list from Open Filament Database tables."""

from __future__ import annotations

import csv
import re
from io import StringIO
from typing import Any

from .codes import (
    label_is_readable,
    lookup_keys,
    nearest_code,
    normalize_code,
    spool_id_from_code,
    stored_identifier,
    text_has_product_tokens,
)
from .skus import KRAFT_LINES, article_records

_HEX_DIGITS = set("0123456789abcdefABCDEF")

# A printed code can live in any of these columns. GTIN, EAN, and UPC are the
# same family of numbers with different widths; article number and SKU are the
# codes a spool label prints when it has no barcode.
_CODE_FIELDS = (
    ("gtin", "gtin"),
    ("ean", "ean"),
    ("upc", "upc"),
    ("article_number", "article"),
    ("sku", "article"),
    ("barcode_identifier", "barcode"),
)
_KIND_RANK = {"gtin": 5, "ean": 4, "upc": 3, "article": 2, "barcode": 1}

# Finishes that change the shelf. A marketing line such as SnapSpeed does not.
_PREFIX_FINISHES = (
    ("Matte", re.compile(r"\bmatte?\b", re.I)),
    ("Silk", re.compile(r"silk|seide", re.I)),
    ("Glow", re.compile(r"glow|leucht|luminous|phosphores", re.I)),
    ("Translucent", re.compile(r"translucent|transparent|transluz|durchsichtig|\bclear\b", re.I)),
)
_CF = re.compile(r"\bcf\b|carbon\s*-?\s*fib(?:er|re)", re.I)
_HF = re.compile(r"\bhf\b|high[\s-]*flow", re.I)
_BASE_MATERIALS = (
    ("pctg", "PCTG"),
    ("petg", "PETG"),
    ("pla", "PLA"),
    ("abs", "ABS"),
    ("asa", "ASA"),
    ("tpu", "TPU"),
    ("nylon", "Nylon"),
    ("pva", "PVA"),
    ("pp", "PP"),
    ("pc", "PC"),
)

_COLOR_LABEL = re.compile(
    r"(?:colou?r|farbe)\s*[:|]?\s*([A-Za-z][A-Za-z][A-Za-z \-]{0,32})",
    re.I,
)
_BRAND_LABEL = re.compile(
    r"\b(?:brand|hersteller|marke)\s*[:|]\s*([A-Za-z][A-Za-z0-9 .+\-]{1,40})",
    re.I,
)
_CODE_LABEL = re.compile(
    r"(?:sku|art(?:icle)?(?:\s*(?:no|nr|number|\.))?|item(?:\s*(?:no|nr|#))?|"
    r"ean|upc|gtin|p/?n|barcode)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-]{3,})",
    re.I,
)
_DIGIT_CODE = re.compile(r"(?<!\d)(\d{12}|\d{13}|\d{14})(?!\d)")
_SNAP_SKU = re.compile(r"(?<!\d)(34\d{3})(?!\d)")
_FSL_CODE = re.compile(r"F[ \t.\-]*SL(?:[ \t.\-_]+[A-Z0-9+]+)+", re.I)
_SUNLU_LOT = re.compile(r"(?<!\d)(\d{8}[A-Z]\d?)(?!\d)", re.I)
_ASIN_CODE = re.compile(r"\bX00[A-Z0-9]{7,10}\b", re.I)
# Words printed on Sunlu end labels, and the catalog color they name.
_COLOR_ALIASES = (
    ("透明雾海蓝", "Transparent Blue"),
    ("雾海蓝", "Transparent Blue"),
    ("克莱因蓝", "Klein Blue"),
    ("klein blue", "Klein Blue"),
    ("薄荷绿色", "Mint Green"),
    ("薄荷绿", "Mint Green"),
    ("樱花粉", "Sakura Pink"),
    ("樱花", "Sakura Pink"),
    ("sakura pink", "Sakura Pink"),
    ("瓷白色", "Ceramic White"),
    ("瓷白", "Ceramic White"),
    ("天空蓝", "Sky Blue"),
    ("天空藍", "Sky Blue"),
    ("香芋紫", "Taro Purple"),
    ("porcelain white", "Ceramic White"),
    ("ceramic white", "Ceramic White"),
    ("sky blue", "Sky Blue"),
    ("taro purple", "Taro Purple"),
    ("mint ice", "Mint Ice"),
)
# Color segment of an F-SL code: F-SL-PETG-PETG-MG-1-RS_B-CD.
# SP is the sakura-pink segment. It is an extra reading of a Sunlu code, not
# the only way a brand, material, and color can name a spool.
_FSL_COLOR_CODES = {
    "MG": "Mint Green",
    "KB": "Klein Blue",
    "TPOH": "Transparent Blue",
    "SP": "Sakura Pink",
    "CM": "Ceramic White",
    "SB": "Sky Blue",
    "TOP": "Taro Purple",
}
# 12-digit readings that are not themselves a product. Real box codes, including
# 921495235855, live in _SUNLU_LABELS. A near-miss may use this pool only when
# the scanned code is not already a published barcode and the label names nothing.
_PHOTO_CODES = (
    "921743394408",
    "921576217139",
    "921601858393",
)
# English end labels: "PETG Red" and "PLA Transparent Mint Ice".
_ENGLISH_COLORS = {
    "red": "Red",
    "blue": "Blue",
    "green": "Green",
    "black": "Black",
    "white": "White",
    "grey": "Grey",
    "gray": "Gray",
    "orange": "Orange",
    "yellow": "Yellow",
    "pink": "Pink",
    "purple": "Purple",
    "brown": "Brown",
    "beige": "Beige",
    "silver": "Silver",
    "gold": "Gold",
    "mint ice": "Mint Ice",
    "mint green": "Mint Green",
    "sky blue": "Sky Blue",
    "ceramic white": "Ceramic White",
    "porcelain white": "Ceramic White",
    "taro purple": "Taro Purple",
    "sakura pink": "Sakura Pink",
    "klein blue": "Klein Blue",
    "transparent blue": "Transparent Blue",
}
_ENGLISH_FINISH = {"transparent", "translucent", "matte", "silk", "glow"}
# End-label codes read from the December 2026 Sunlu boxes. The printed barcode
# is a 12-digit Code 128, not the EAN stored on an older Amazon row.
_SUNLU_LABELS = (
    {
        "codes": ("921743394408", "F-SL-PLA-PLA-TPOH-1-N-CD"),
        "brand": "SUNLU",
        "line": "PLA",
        "material": "PLA",
        "color": "Transparent Blue",
        "color_hex": "#7EB6FF",
        "nominal_weight": 1000,
    },
    {
        "codes": ("921576217139", "F-SL-PLA-PLA-KB-1-N-CD"),
        "brand": "SUNLU",
        "line": "PLA",
        "material": "PLA",
        "color": "Klein Blue",
        "color_hex": "#002FA7",
        "nominal_weight": 1000,
    },
    {
        "codes": ("921601839408", "F-SL-PETG-PETG-MG-1-RS_B-CD"),
        "brand": "SUNLU",
        "line": "PETG",
        "material": "PETG",
        "color": "Mint Green",
        "color_hex": "#44C2AD",
        "nominal_weight": 1000,
    },
    {
        "codes": ("921495235855", "F-SL-PLA-PLA+2-CM-1-RS_B-CD"),
        "brand": "SUNLU",
        "line": "PLA+ 2.0",
        "material": "PLA",
        "color": "Ceramic White",
        "color_hex": "#F4F9FF",
        "nominal_weight": 1000,
    },
    {
        "codes": ("921601856819", "F-SL-PETG-PETG-SB-1-RS_B-CD"),
        "brand": "SUNLU",
        "line": "PETG",
        "material": "PETG",
        "color": "Sky Blue",
        "color_hex": "#40B6E4",
        "nominal_weight": 1000,
    },
    {
        "codes": ("921250706304", "F-SL-PLA-PLAMT-TOP-1-RS_B-CD"),
        "brand": "SUNLU",
        "line": "PLA-Meta",
        "material": "PLA",
        "color": "Taro Purple",
        "color_hex": "#A54DCF",
        "nominal_weight": 1000,
    },
    {
        "codes": ("05760914A",),
        "brand": "SUNLU",
        "line": "PETG",
        "material": "PETG",
        "color": "Red",
        "color_hex": "#F61F1F",
        "nominal_weight": 1000,
    },
    {
        "codes": ("00260626E2",),
        "brand": "SUNLU",
        "line": "Translucent PLA",
        "material": "PLA",
        "color": "Mint Ice",
        "color_hex": "#C8F0E4",
        "nominal_weight": 1000,
    },
)
_OTHER_BRAND = re.compile(r"\b(?:sunlu|bambu|prusa|polymaker|esun|eryone|overture|hatchbox)\b", re.I)
_SPACED_CODE = re.compile(r"(?<!\d)(?:\d[\s-]?){11,16}\d(?!\d)")
_MATERIAL_WORD = re.compile(r"\b(PCTG|PETG|PLA|ABS|ASA|TPU|Nylon|PVA|PP|PC)\b", re.I)
_GRAMS = re.compile(r"(?:>|ca\.?\s*)?(\d{2,4})\s*g\b", re.I)
_REMAINING_HINT = re.compile(r"übrig|ubrig|rest|offen|remaining|\bleft\b", re.I)
_STOP = {
    "the", "and", "for", "with", "spool", "net", "weight", "nozzle", "print", "temp",
    "bed", "fan", "diameter", "www", "com", "filament", "color", "colour", "farbe",
    "brand", "hersteller", "material", "sku", "ean", "upc", "gtin", "barcode",
    "https", "http", "label", "made", "china",
}
_KEEP_SHORT = {"pla", "abs", "asa", "tpu", "petg", "pctg", "pva", "pc", "pp", "pa", "cf", "hf"}
_CANDIDATE_LIMIT = 8
_SCORE_FLOOR = 8


def _as_float(value: str | None, default: float | None = None) -> float | None:
    if value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def normalize_hex(value: str | None) -> str:
    """Return a ``#RRGGBB`` color or a neutral grey."""
    text = (value or "").strip()
    if text.startswith("[") and "#" in text:
        start = text.find("#")
        text = text[start:]
    if text.startswith("#"):
        text = text[1:]
    text = text.split(",")[0].strip().strip("'\"")
    if len(text) >= 6 and set(text[:6]) <= _HEX_DIGITS:
        return f"#{text[:6].upper()}"
    return "#9E9E9E"


def _index_rows(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {row["id"]: row for row in rows if row.get("id")}


def _put(index: dict[str, dict[str, Any]], key: str, item: dict[str, Any], kind: str, stats: dict[str, int]) -> None:
    if not key:
        return
    existing = index.get(key)
    if existing is None:
        index[key] = item
        stats[kind] = stats.get(kind, 0) + 1
        return
    if _KIND_RANK.get(kind, 0) > _KIND_RANK.get(str(existing.get("match") or ""), 0):
        index[key] = item
        stats[kind] = stats.get(kind, 0) + 1
        return
    stats["collisions"] += 1


def _base_material(text: str) -> str:
    folded = text.casefold()
    for token, label in _BASE_MATERIALS:
        if re.search(rf"\b{token}\b", folded):
            return label
    if re.search(r"\bpa\d*\b", folded):
        return "Nylon"
    return ""


def filament_type(line: str = "", material: str = "") -> str:
    """Fine kind, shared by every brand.

    SnapSpeed PLA and another maker's plain PLA are both PLA. Matte PLA,
    Silk PLA, Glow PLA, Translucent PLA, PLA-CF, and PETG HF stay apart.
    The brand is not part of the name.
    """
    line_text = str(line or "")
    material_text = str(material or "")
    base = _base_material(material_text) or _base_material(line_text)
    if not base:
        cleaned = material_text.strip() or line_text.strip()
        return cleaned or "Filament"
    hay = f"{line_text} {material_text}"
    prefixes = [label for label, pattern in _PREFIX_FINISHES if pattern.search(hay)]
    name = f"{' '.join(prefixes)} {base}".strip() if prefixes else base
    if _CF.search(hay) and not name.endswith("-CF"):
        name = f"{name}-CF"
    if _HF.search(hay) and not re.search(r"\bHF\b", name):
        name = f"{name} HF"
    return name


def filament_type_of(product: dict[str, Any] | None) -> str:
    item = product or {}
    stored = str(item.get("kind") or "").strip()
    if stored:
        return stored
    return filament_type(str(item.get("line") or ""), str(item.get("material") or ""))


def _product_from_size(
    size: dict[str, str],
    brand_by_id: dict[str, dict[str, str]],
    filament_by_id: dict[str, dict[str, str]],
    variant_by_id: dict[str, dict[str, str]],
) -> dict[str, Any] | None:
    """Join one size to its color and brand. Sizes without a weight are skipped."""
    weight = _as_float(size.get("filament_weight"))
    if weight is None or weight <= 0:
        return None
    variant = variant_by_id.get(size.get("variant_id", ""))
    filament = filament_by_id.get(variant.get("filament_id", "")) if variant else None
    if variant is None or filament is None:
        return None
    brand = brand_by_id.get(filament.get("brand_id", ""))
    codes = [(size.get(field) or "").strip() for field, _kind in _CODE_FIELDS]
    line = filament.get("name") or ""
    material = filament.get("material") or ""
    return {
        "barcode": next((code for code in codes if code), ""),
        "brand": (brand or {}).get("name") or "Unknown",
        "line": line,
        "material": material,
        "color": variant.get("name") or "",
        "color_hex": normalize_hex(variant.get("color_hex")),
        "diameter": _as_float(size.get("diameter"), 1.75),
        "nominal_weight": weight,
        "density": _as_float(filament.get("density"), 1.24),
        "empty_spool_weight": _as_float(size.get("empty_spool_weight")),
        "catalog_size_id": size.get("id") or "",
        "source": "catalog",
        "kind": filament_type(line, material),
    }


def build_catalog(
    brands: list[dict[str, str]],
    filaments: list[dict[str, str]],
    variants: list[dict[str, str]],
    sizes: list[dict[str, str]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Join the four tables into a code index and the full product list.

    The product list keeps sizes that have no barcode, so a label with only
    brand and color can still be matched. The index stores every published
    GTIN, EAN, UPC, article number, and SKU.
    """
    brand_by_id = _index_rows(brands)
    filament_by_id = _index_rows(filaments)
    variant_by_id = _index_rows(variants)
    index: dict[str, dict[str, Any]] = {}
    products: list[dict[str, Any]] = []
    stats = {"gtin": 0, "ean": 0, "upc": 0, "article": 0, "barcode": 0, "skipped": 0, "collisions": 0}

    for size in sizes:
        product = _product_from_size(size, brand_by_id, filament_by_id, variant_by_id)
        if product is None:
            stats["skipped"] += 1
            continue
        products.append(product)
        indexed = False
        for field, kind in _CODE_FIELDS:
            raw = (size.get(field) or "").strip()
            key = normalize_code(raw)
            if not key:
                continue
            indexed = True
            item = dict(product)
            item["match"] = kind
            if kind == "gtin" or not product.get("barcode"):
                item["barcode"] = raw
            _put(index, key, item, kind, stats)
        if not indexed:
            stats["skipped"] += 1
    return index, products, stats


def build_index(
    brands: list[dict[str, str]],
    filaments: list[dict[str, str]],
    variants: list[dict[str, str]],
    sizes: list[dict[str, str]],
) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """Join the four catalog tables into a code-to-filament map."""
    index, _products, stats = build_catalog(brands, filaments, variants, sizes)
    return index, stats


def lookup_item(index: dict[str, dict[str, Any]], raw: str) -> dict[str, Any] | None:
    """Return the catalog filament for a scanned code, without the match flag."""
    for key in lookup_keys(raw):
        item = index.get(key)
        if item is None:
            continue
        return {field: value for field, value in item.items() if field != "match"}
    return None


def _contains_phrase(haystack: str, phrase: str) -> bool:
    text = (phrase or "").strip().casefold()
    if len(text) < 2:
        return False
    return re.search(rf"(?<![a-z0-9]){re.escape(text)}(?![a-z0-9])", haystack) is not None


def _named(haystack: str, phrase: str) -> bool:
    """A catalog name of at least three characters. ``Re`` is not a color hit."""
    if len((phrase or "").strip()) < 3:
        return False
    return _contains_phrase(haystack, phrase)


def search_products(products: list[dict[str, Any]], query: str, limit: int = 30) -> dict[str, Any]:
    """Find catalog filaments by brand, line, material, color, or code.

    Every word has to occur. A short query returns nothing, so opening the
    form does not dump the catalog. ``truncated`` tells the panel to ask for
    a color or a material.
    """
    text = (query or "").strip()[:80]
    tokens = [part.casefold() for part in text.split() if part]
    if not tokens or len("".join(tokens)) < 2:
        return {"matches": [], "truncated": False}
    matched: list[dict[str, Any]] = []
    for product in products:
        haystack = " ".join(
            str(product.get(field) or "")
            for field in ("brand", "line", "material", "color", "kind", "barcode")
        ).casefold()
        if all(token in haystack for token in tokens):
            matched.append(product)
    matched.sort(
        key=lambda item: (
            str(item.get("brand") or "").casefold(),
            str(item.get("line") or "").casefold(),
            str(item.get("color") or "").casefold(),
            float(item.get("nominal_weight") or 0),
        )
    )
    return {"matches": matched[:limit], "truncated": len(matched) > limit}


def _query_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for token in re.findall(r"[a-z0-9+]+", (text or "").casefold()):
        if token in _STOP:
            continue
        if len(token) >= 3 or token in _KEEP_SHORT:
            tokens.append(token)
    return tokens


def rank_products(products: list[dict[str, Any]], text: str, limit: int = _CANDIDATE_LIMIT) -> dict[str, Any]:
    """Rank the whole catalog against words read from a label.

    Brand, color, and line are worth more than a stray material word, so a
    long label does not have to contain every catalog field.
    """
    folded = (text or "").casefold()
    tokens = _query_tokens(folded)
    if not tokens and len(folded.strip()) < 2:
        return {"matches": [], "truncated": False}
    scored: list[tuple[int, dict[str, Any]]] = []
    for product in products:
        brand = str(product.get("brand") or "")
        line = str(product.get("line") or "")
        material = str(product.get("material") or "")
        color = str(product.get("color") or "")
        score = 0
        if _named(folded, brand):
            score += 10
        if _named(folded, color):
            score += 8
        if _named(folded, line):
            score += 7
        if _named(folded, material):
            score += 3
        haystack = " ".join((brand, line, material, color)).casefold()
        overlap = 0
        for token in tokens:
            if _contains_phrase(haystack, token):
                overlap += 1
        score += min(overlap, 4)
        if score >= _SCORE_FLOOR:
            scored.append((score, product))
    scored.sort(
        key=lambda pair: (
            -pair[0],
            str(pair[1].get("brand") or "").casefold(),
            str(pair[1].get("line") or "").casefold(),
            str(pair[1].get("color") or "").casefold(),
        )
    )
    return {"matches": [product for _score, product in scored[:limit]], "truncated": len(scored) > limit}


def extract_codes(text: str) -> list[str]:
    """Pull GTIN, EAN, UPC, labeled codes, and Snapmaker 34xxx SKUs out of OCR text."""
    found: list[str] = []

    def add(raw: str) -> None:
        value = (raw or "").strip()
        if value and value not in found:
            found.append(value)

    for match in _CODE_LABEL.finditer(text or ""):
        add(match.group(1))
    for match in _DIGIT_CODE.finditer(text or ""):
        add(match.group(1))
    for match in _SPACED_CODE.finditer(text or ""):
        window = (text or "")[max(0, match.start() - 16) : match.end() + 16]
        # Print temperatures such as 230-240 and 100-200 are not a barcode.
        if re.search(r"temp|°|℃|mm\s*/\s*s|mms|mmys", window, re.I):
            continue
        compact = re.sub(r"\D", "", match.group(0))
        if len(compact) in (12, 13, 14):
            add(compact)
    for match in _SNAP_SKU.finditer(text or ""):
        add(match.group(1))
    for match in _FSL_CODE.finditer(text or ""):
        parts = re.sub(r"[\s.]+", "-", match.group(0).upper()).split("-")
        add("-".join(part for part in parts if part))
    for match in _SUNLU_LOT.finditer(text or ""):
        add(match.group(1).upper())
    for match in _ASIN_CODE.finditer(text or ""):
        add(match.group(0).upper())
    return found


def _with_color_aliases(text: str) -> str:
    """Append the catalog color when a Sunlu label prints it in Chinese."""
    raw = text or ""
    folded = raw.casefold()
    extra: list[str] = []
    for source, catalog_color in _COLOR_ALIASES:
        if source.casefold() in folded and catalog_color.casefold() not in folded:
            extra.append(catalog_color)
    if not extra:
        return raw
    return raw + "\n" + "\n".join(extra)


def parse_label_fields(text: str, products: list[dict[str, Any]]) -> dict[str, Any]:
    """Read brand, line, material, and color words that are actually on the label.

    A brand is set only when the catalog name occurs in the text, or the label
    itself has a brand line. Nothing is filled in from a guess.
    """
    raw = text or ""
    folded = raw.casefold()
    brand = ""
    names = sorted({str(item.get("brand") or "") for item in products if item.get("brand")}, key=len, reverse=True)
    for name in names:
        if name.casefold() == "unknown" or len(name.strip()) < 3:
            continue
        if _contains_phrase(folded, name):
            brand = name
            break
    if not brand:
        labeled = _BRAND_LABEL.search(raw)
        if labeled:
            brand = re.sub(r"\s+", " ", labeled.group(1)).strip(" -:")
    material = ""
    material_match = _MATERIAL_WORD.search(raw)
    if material_match:
        material = material_match.group(1).upper() if material_match.group(1).casefold() != "nylon" else "Nylon"
    color = ""
    color_match = _COLOR_LABEL.search(raw)
    if color_match:
        color = re.split(
            r"\b(?:diameter|print|bed|net|fan|sku|temp|weight|mm)\b",
            color_match.group(1),
            maxsplit=1,
            flags=re.I,
        )[0]
        color = re.sub(r"\s+", " ", color).strip(" -:")
    line = ""
    lines = list(KRAFT_LINES)
    for item in products:
        if brand and str(item.get("brand") or "").casefold() != brand.casefold():
            continue
        name = str(item.get("line") or "").strip()
        if name:
            lines.append(name)
    for name in sorted(set(lines), key=len, reverse=True):
        if _contains_phrase(folded, name):
            line = name
            break
    if not line and material:
        hinted = filament_type(raw, material)
        if hinted.casefold() != material.casefold():
            line = hinted
    grams = None
    if _REMAINING_HINT.search(raw):
        grams_match = _GRAMS.search(raw)
        if grams_match:
            value = int(grams_match.group(1))
            if 10 <= value <= 2000:
                grams = value
    return {"brand": brand, "line": line, "material": material, "color": color, "grams": grams}


def merge_snapmaker_articles(
    index: dict[str, dict[str, Any]],
    products: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Add photographed Snapmaker SKUs as article numbers.

    A published GTIN or article already stored under that key is left alone.
    The copies are new, so a caller's catalog is not rewritten in place.
    """
    merged_index = dict(index)
    merged_products = list(products)
    have = {
        normalize_code(str(product.get("barcode") or ""))
        for product in merged_products
        if normalize_code(str(product.get("barcode") or ""))
    }
    for product in article_records():
        key = normalize_code(str(product.get("barcode") or ""))
        if not key:
            continue
        if key not in merged_index:
            item = dict(product)
            item["kind"] = filament_type(str(item.get("line") or ""), str(item.get("material") or ""))
            item["match"] = "article"
            merged_index[key] = item
        if key not in have:
            public = dict(product)
            public["kind"] = filament_type(str(public.get("line") or ""), str(public.get("material") or ""))
            merged_products.append(public)
            have.add(key)
    return merged_index, merged_products


def _published_label_product(products: list[dict[str, Any]], spec: dict[str, Any]) -> dict[str, Any] | None:
    """The catalog row these end-label codes belong to, when the catalog already has it."""
    wanted = float(spec["nominal_weight"])
    hits: list[dict[str, Any]] = []
    for product in products:
        if str(product.get("brand") or "").casefold() != str(spec["brand"]).casefold():
            continue
        if _fold_line(str(product.get("line") or "")) != _fold_line(str(spec["line"])):
            continue
        if str(product.get("color") or "").casefold() != str(spec["color"]).casefold():
            continue
        try:
            weight = float(product.get("nominal_weight"))
            diameter = float(product.get("diameter") or 1.75)
        except (TypeError, ValueError):
            continue
        if abs(weight - wanted) > 1 or abs(diameter - 1.75) > 0.05:
            continue
        hits.append(product)
    coded = [item for item in hits if str(item.get("barcode") or "").strip()]
    if len(coded) == 1:
        return coded[0]
    if len(hits) == 1:
        return hits[0]
    return None


def merge_sunlu_labels(
    index: dict[str, dict[str, Any]],
    products: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Index the Code 128 and F-SL codes printed on Sunlu end labels.

    Those numbers are not EAN-13s, so the Open Filament Database does not
    carry them. The copies are new; the stored catalog is not rewritten.
    """
    merged_index = dict(index)
    for spec in _SUNLU_LABELS:
        published = _published_label_product(products, spec)
        if published is not None:
            item = dict(published)
            if not str(item.get("barcode") or "").strip():
                item["barcode"] = spec["codes"][0]
        else:
            item = {
                "barcode": spec["codes"][0],
                "brand": spec["brand"],
                "line": spec["line"],
                "material": spec["material"],
                "color": spec["color"],
                "color_hex": spec["color_hex"],
                "diameter": 1.75,
                "nominal_weight": float(spec["nominal_weight"]),
                "density": 1.24,
                "source": "label",
            }
        item["kind"] = filament_type(str(item.get("line") or ""), str(item.get("material") or ""))
        for code in spec["codes"]:
            for key in lookup_keys(code):
                if key and key not in merged_index:
                    merged_index[key] = dict(item)
    return merged_index, products


def _article_color(text: str) -> str:
    folded = (text or "").casefold()
    names = sorted(
        {str(row.get("color") or "") for row in article_records() if row.get("color")},
        key=len,
        reverse=True,
    )
    for name in names:
        if _contains_phrase(folded, name):
            return name
    return ""


def _snapmaker_label(text: str, codes: list[str], parsed: dict[str, Any]) -> bool:
    """Kraft labels name a line and a 34xxx SKU. They do not print the brand."""
    if _OTHER_BRAND.search(text or ""):
        return False
    for raw in codes:
        if re.fullmatch(r"34\d{3}", normalize_code(raw) or ""):
            return True
    return str(parsed.get("line") or "") in KRAFT_LINES


def _fold_line(value: str) -> str:
    """Compare product lines when a label prints ``PLA+`` and the shelf says ``PLA Plus``."""
    text = (value or "").casefold().replace("+", " plus ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _specific_names(text: str, names: list[str], *, folded: bool = False) -> list[str]:
    """Names that occur in the text, longest first.

    A shorter name that sits inside a longer hit is dropped, so ``White`` does
    not also match once ``White to Glow Blue`` has matched.
    """
    hits: list[str] = []
    seen: set[str] = set()
    for name in names:
        key = _fold_line(name) if folded else (name or "").casefold()
        if not key or key in seen:
            continue
        if folded:
            if key not in _fold_line(text):
                continue
        elif not _contains_phrase((text or "").casefold(), name):
            continue
        seen.add(key)
        hits.append(name)
    hits.sort(key=lambda name: len(_fold_line(name) if folded else name), reverse=True)
    kept: list[str] = []
    for name in hits:
        probe = _fold_line(name) if folded else name.casefold()
        covered = False
        for longer in kept:
            other = _fold_line(longer) if folded else longer.casefold()
            if probe != other and probe in other:
                covered = True
                break
        if not covered:
            kept.append(name)
    return kept


def _narrow_shelf(
    items: list[dict[str, Any]],
    field: str,
    names: list[str],
    *,
    folded: bool = False,
) -> list[dict[str, Any]]:
    if not names:
        return items
    wanted = {_fold_line(name) if folded else name.casefold() for name in names}
    picked: list[dict[str, Any]] = []
    for item in items:
        value = str(item.get(field) or "")
        key = _fold_line(value) if folded else value.casefold()
        if key in wanted:
            picked.append(item)
    return picked


def _match_shelf(inventory: Any, text: str, parsed: dict[str, Any]) -> dict[str, Any] | None:
    """Rank rolls already on the shelf from words on the label.

    A single brand plus color, or brand plus line, is a confident hit. Several
    rolls that still fit are a list the panel can show. Nothing here means the
    catalog may still know the filament.
    """
    if inventory is None or not (text or "").strip():
        return None
    products = [item for item in inventory.products.values() if str(item.get("brand") or "").strip()]
    if not products:
        return None
    by_brand = {str(item.get("brand") or "").casefold(): str(item.get("brand") or "") for item in products}
    named = _specific_names(text, list(by_brand.values()))
    brand = named[0] if named else ""
    parsed_brand = str(parsed.get("brand") or "")
    if not brand and parsed_brand.casefold() in by_brand:
        brand = by_brand[parsed_brand.casefold()]
    if not brand:
        return None
    owned = [item for item in products if str(item.get("brand") or "").casefold() == brand.casefold()]
    colors = _specific_names(text, [str(item.get("color") or "") for item in owned])
    lines = _specific_names(text, [str(item.get("line") or "") for item in owned], folded=True)
    if colors and lines:
        both = _narrow_shelf(_narrow_shelf(owned, "color", colors), "line", lines, folded=True)
        matched = both or _narrow_shelf(owned, "color", colors) or _narrow_shelf(owned, "line", lines, folded=True)
    elif colors:
        matched = _narrow_shelf(owned, "color", colors)
    elif lines:
        matched = _narrow_shelf(owned, "line", lines, folded=True)
    else:
        matched = owned
    if not matched:
        return None
    public = [_public_product(item) for item in matched]
    identified = bool(colors or lines)
    if len(public) == 1 and (identified or len(owned) == 1):
        return {
            "status": "known",
            "source": "inventory",
            "code": str(public[0].get("barcode") or ""),
            "product": public[0],
            "parsed": parsed,
        }
    return {
        "status": "candidates",
        "code": "",
        "matches": public[:_CANDIDATE_LIMIT],
        "truncated": len(public) > _CANDIDATE_LIMIT,
        "parsed": parsed,
        "broad": not identified,
    }


def _same_shelf_product(inventory: Any, product: dict[str, Any]) -> dict[str, Any] | None:
    """The spool already on the shelf when the catalog barcode is a different code.

    Sunlu rolls in this inventory were stored under an Amazon ASIN. The number
    printed on the box is the GTIN. Brand, line, and color together name one
    filament; a second shelf row with the same three stays unmatched.
    """
    if inventory is None:
        return None
    brand = str(product.get("brand") or "").strip().casefold()
    line = str(product.get("line") or "").strip().casefold()
    color = str(product.get("color") or "").strip().casefold()
    if not brand or not line or not color:
        return None
    found: list[dict[str, Any]] = []
    for item in inventory.products.values():
        if str(item.get("brand") or "").strip().casefold() != brand:
            continue
        if _fold_line(str(item.get("line") or "")) != _fold_line(line):
            continue
        if str(item.get("color") or "").strip().casefold() != color:
            continue
        found.append(item)
        if len(found) > 1:
            return None
    return found[0] if found else None


def _known_product(
    inventory: Any,
    product: dict[str, Any],
    code: str,
    parsed: dict[str, Any],
) -> dict[str, Any]:
    barcode = str(product.get("barcode") or code or "")
    existing = inventory.find_product_by_barcode(barcode) if inventory is not None and barcode else None
    if existing is None:
        existing = _same_shelf_product(inventory, product)
    if existing is not None:
        return {"status": "known", "source": "inventory", "code": barcode, "product": existing, "parsed": parsed}
    return {
        "status": "known",
        "source": "catalog",
        "code": barcode or code,
        "product": _public_product(product),
        "parsed": parsed,
    }


def _public_product(product: dict[str, Any]) -> dict[str, Any]:
    item = {field: value for field, value in product.items() if field != "match"}
    item["kind"] = filament_type_of(item)
    return item


def _material_of(item: dict[str, Any]) -> str:
    """Base polymer of a product. High Speed PETG stays PETG; it is not PLA."""
    raw = f"{item.get('material') or ''} {item.get('line') or ''}"
    match = _MATERIAL_WORD.search(raw)
    if not match:
        return ""
    token = match.group(1)
    return "Nylon" if token.casefold() == "nylon" else token.upper()


def _fsl_parts(text: str) -> tuple[str, str, str, str] | None:
    """F-SL segments.

    OCR often reads the first hyphen as a dot, or drops the hyphens entirely:
    ``F.SL-PETG-...`` and ``FSLPETGPETGSP1RS``. ``PLA+2`` keeps the plus, and
    ``PLAMT`` is the PLA-Meta segment.
    """
    separated = re.search(
        r"F[.\-]SL[.\-]([A-Z][A-Z0-9+]*)[.\-]([A-Z][A-Z0-9+]*)[.\-]([A-Z0-9]{2,4})(?:[.\-](\d+))?",
        text or "",
        re.I,
    )
    if separated:
        return separated.groups()  # type: ignore[return-value]
    glued = re.search(
        r"F[\s.\-]*SL[\s.\-]*(PETG|PLA\+2|PLA|ABS|ASA|TPU|PCTG)"
        r"[\s.\-]*(PETG|PLA\+2|PLAMT|PLA|ABS|ASA|TPU|PCTG)"
        r"[\s.\-]*([A-Z0-9]{2,4})[\s.\-]*(\d)",
        text or "",
        re.I,
    )
    if not glued:
        return None
    return glued.groups()  # type: ignore[return-value]


def _fsl_material_line(family: str, second: str) -> tuple[str, str]:
    """Polymer and product line from the two material segments of an F-SL code."""
    token = (second or "").upper().replace(" ", "")
    if token.startswith("PLA+") or token.startswith("PLA＋"):
        return "PLA", "PLA+ 2.0" if "2" in token else "PLA+"
    if token.replace("-", "") in {"PLAMT", "PLAMETA"}:
        return "PLA", "PLA-Meta"
    material = "PLA" if token.startswith("PLA") else token
    if material not in {"PETG", "PLA", "ABS", "ASA", "TPU", "PCTG"}:
        family_token = (family or "").upper()
        if family_token in {"PETG", "PLA", "ABS", "ASA", "TPU", "PCTG"}:
            material = family_token
    return material, material


def _english_sticker(text: str) -> tuple[str, str, str] | None:
    """Material, line, and color from ``PETG Red`` or ``PLA Transparent Mint Ice``."""
    match = re.search(r"\b(PETG|PLA|ABS|ASA|TPU|PCTG)\b", text or "", re.I)
    if not match:
        return None
    material = match.group(1).upper()
    words: list[str] = []
    for word in re.findall(r"[A-Za-z]+", (text or "")[match.end() :]):
        if word.casefold() in _STOP or word.casefold() in {"mm", "kg", "temperature", "resistance", "speed"}:
            break
        words.append(word)
        if len(words) >= 4:
            break
    if not words:
        return None

    def known(phrase_words: list[str]) -> str:
        for size in (3, 2, 1):
            if len(phrase_words) < size:
                continue
            phrase = " ".join(phrase_words[:size]).casefold()
            if phrase in _ENGLISH_COLORS:
                return _ENGLISH_COLORS[phrase]
        return ""

    color = known(words)
    line = ""
    if not color and words[0].casefold() in _ENGLISH_FINISH:
        finish = words[0].casefold()
        color = known(words[1:])
        if color and finish in {"transparent", "translucent"} and material == "PLA":
            line = "Translucent PLA"
        elif color and finish == "matte":
            line = f"Matte {material}"
        elif color and finish == "silk":
            line = f"Silk {material}"
        elif color and finish == "glow":
            line = f"Glow {material}"
    if not color:
        return None
    return material, line, color


def _color_from_text(text: str, products: list[dict[str, Any]], brand: str) -> str:
    """The catalog color named on the label, including a Sunlu Chinese name."""
    folded = (text or "").casefold()
    for source, catalog_color in _COLOR_ALIASES:
        if source.casefold() in folded:
            return catalog_color
    names = {
        str(item.get("color") or "")
        for item in products
        if item.get("color") and (not brand or str(item.get("brand") or "").casefold() == brand.casefold())
    }
    for name in sorted(names, key=len, reverse=True):
        if len(name.strip()) < 3:
            continue
        if _contains_phrase(folded, name):
            return name
    return ""


def _enrich_parsed(parsed: dict[str, Any], text: str, products: list[dict[str, Any]]) -> None:
    """Fill brand, material, color, and spool weight from an F-SL code or a color name."""
    if not parsed.get("brand") and re.search(r"\bsunlu\b", text or "", re.I):
        parsed["brand"] = "SUNLU"
    parts = _fsl_parts(text)
    if parts:
        family, second, color_code, kilos = parts
        material, line = _fsl_material_line(family, second)
        if not parsed.get("brand"):
            parsed["brand"] = "SUNLU"
        if not parsed.get("material"):
            parsed["material"] = material
        if not parsed.get("line") or str(parsed.get("line") or "").casefold() == str(parsed.get("material") or "").casefold():
            parsed["line"] = line
        if not parsed.get("color"):
            token = color_code.upper()
            # A glossy sticker often makes the S in SP look like a 5.
            parsed["color"] = _FSL_COLOR_CODES.get(token) or _FSL_COLOR_CODES.get(token.replace("5", "S"), "")
        if kilos and not parsed.get("nominal"):
            parsed["nominal"] = int(kilos) * 1000
    if re.search(r"PLA\s*\+\s*2(?:\.0)?", text or "", re.I):
        if str(parsed.get("line") or "").casefold() in {"", "pla", "pla+"}:
            parsed["line"] = "PLA+ 2.0"
            if not parsed.get("material"):
                parsed["material"] = "PLA"
    if re.search(r"PLA\s*[-]?\s*META", text or "", re.I):
        if str(parsed.get("line") or "").casefold() in {"", "pla"}:
            parsed["line"] = "PLA-Meta"
            if not parsed.get("material"):
                parsed["material"] = "PLA"
    if not parsed.get("color"):
        english = _english_sticker(text)
        if english:
            material, line, color = english
            if not parsed.get("material"):
                parsed["material"] = material
            parsed["color"] = color
            current = str(parsed.get("line") or "")
            if line and (not current or current.casefold() == material.casefold()):
                parsed["line"] = line
            # These English end labels print the color on the sticker and SUNLU
            # on the box. A photo that reads the sticker and "Made in China" but
            # misses the logo is still that SUNLU spool. Another brand already
            # named on the label is left as it is.
            if (
                not parsed.get("brand")
                and not _OTHER_BRAND.search(text or "")
                and re.search(r"made\s+in\s+china", text or "", re.I)
            ):
                parsed["brand"] = "SUNLU"
    if not parsed.get("color"):
        parsed["color"] = _color_from_text(text, products, str(parsed.get("brand") or ""))
    if not parsed.get("nominal"):
        kilos = re.search(r"(\d)\s*kg\b", text or "", re.I)
        if kilos:
            parsed["nominal"] = int(kilos.group(1)) * 1000


def _prefer_published(hits: list[dict[str, Any]]) -> dict[str, Any] | None:
    """One catalog row when a single published barcode names that color and weight."""
    if len(hits) == 1:
        return hits[0]
    coded = [item for item in hits if str(item.get("barcode") or "").strip()]
    if len(coded) == 1:
        return coded[0]
    return None


def label_consistent(product: dict[str, Any], brand: str, material: str) -> bool:
    """True when a shelf row is the same brand and polymer the label named."""
    if not brand or not material or not product:
        return False
    if str(product.get("brand") or "").casefold() != str(brand).casefold():
        return False
    return _material_of(product) == str(material).upper()


def _label_draft(parsed: dict[str, Any], code: str) -> dict[str, Any]:
    """A spool the label named, even when the catalog has no row for it."""
    material = str(parsed.get("material") or "")
    line = str(parsed.get("line") or material)
    nominal = parsed.get("nominal")
    try:
        weight = float(nominal) if nominal else 1000.0
    except (TypeError, ValueError):
        weight = 1000.0
    return {
        "barcode": stored_identifier(code) or "",
        "brand": str(parsed.get("brand") or ""),
        "line": line,
        "material": material,
        "color": str(parsed.get("color") or ""),
        "color_hex": "#9E9E9E",
        "diameter": 1.75,
        "nominal_weight": weight,
        "density": 1.24,
        "source": "label",
    }


def _identify_product(
    inventory: Any,
    products: list[dict[str, Any]],
    parsed: dict[str, Any],
    explicit: str,
    codes: list[str],
) -> dict[str, Any] | None:
    """Name one spool from any vendor's brand and material.

    Another brand is never a suggestion. Another color of this brand and
    material is returned aside, and only when that color is already on the
    shelf. It is not the spool the label named.
    """
    brand = str(parsed.get("brand") or "").strip()
    material = str(parsed.get("material") or "").strip()
    color = str(parsed.get("color") or "").strip()
    if not brand or not (material or color):
        return None
    line = str(parsed.get("line") or "")
    nominal = parsed.get("nominal")
    code = explicit or (codes[0] if codes else "")
    brand_key = brand.casefold()
    material_key = material.upper()

    def publish(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [_public_product(item) for item in items]

    def same_brand(item: dict[str, Any]) -> bool:
        return str(item.get("brand") or "").casefold() == brand_key

    def same_material(item: dict[str, Any]) -> bool:
        if not material_key:
            return True
        return _material_of(item) == material_key

    shelf: list[dict[str, Any]] = []
    if inventory is not None:
        for item in inventory.products.values():
            if same_brand(item) and same_material(item):
                shelf.append(item)
    shelf_color = [
        item for item in shelf if color and str(item.get("color") or "").casefold() == color.casefold()
    ]
    if line and shelf_color:
        lined = [item for item in shelf_color if _fold_line(str(item.get("line") or "")) == _fold_line(line)]
        # The label named this line. A different line of the same color, such as
        # High Speed PETG for a plain PETG sticker, is not this spool.
        shelf_color = lined
    others = [
        item
        for item in shelf
        if not color or str(item.get("color") or "").casefold() != color.casefold()
    ]
    aside = publish(others)[:_CANDIDATE_LIMIT]

    if len(shelf_color) == 1:
        product = shelf_color[0]
        return {
            "status": "known",
            "source": "inventory",
            "code": str(product.get("barcode") or code),
            "product": product,
            "parsed": parsed,
            "matches": [],
            "other_colors": aside,
        }
    if len(shelf_color) > 1:
        chosen = _prefer_published(shelf_color) or shelf_color[0]
        bound = _known_product(inventory, chosen, code, parsed)
        bound["matches"] = []
        bound["other_colors"] = aside
        return bound

    catalog_hits: list[dict[str, Any]] = []
    if color and material:
        for product in products:
            if not same_brand(product) or not same_material(product):
                continue
            if str(product.get("color") or "").casefold() != color.casefold():
                continue
            catalog_hits.append(product)
        if line:
            lined = [item for item in catalog_hits if _fold_line(str(item.get("line") or "")) == _fold_line(line)]
            catalog_hits = lined
        if nominal:
            weighed: list[dict[str, Any]] = []
            for item in catalog_hits:
                try:
                    weight = float(item.get("nominal_weight") or 0)
                except (TypeError, ValueError):
                    continue
                if abs(weight - float(nominal)) <= 1:
                    weighed.append(item)
            if weighed:
                catalog_hits = weighed
    chosen = _prefer_published(catalog_hits) if catalog_hits else None
    if chosen is None and len(catalog_hits) > 1:
        catalog_hits.sort(
            key=lambda item: (
                0 if str(item.get("barcode") or "").strip() else 1,
                abs(float(item.get("nominal_weight") or 0) - float(nominal or 1000)),
                str(item.get("line") or "").casefold(),
            )
        )
        chosen = catalog_hits[0]
    if chosen is not None:
        bound = _known_product(inventory, chosen, code, parsed)
        bound["matches"] = []
        bound["other_colors"] = aside
        return bound
    if brand and material:
        draft = _label_draft(parsed, code)
        if color:
            draft["color"] = color
        return {
            "status": "known",
            "source": "label",
            "code": draft["barcode"] or code,
            "product": draft,
            "parsed": parsed,
            "matches": [],
            "other_colors": aside,
        }
    return None


_PLA_PLUS = re.compile(r"PLA\s*\+", re.I)
_SEPARATE_PC = re.compile(r"\bPC\b", re.I)
_RAINBOW_WORD = re.compile(r"rainbow|regenbogen", re.I)
_VARIANT_LINE = re.compile(r"^\d{2,3}$")


def _separate_pc(text: str) -> bool:
    """A PC word of its own. ``1PC`` is a quantity, ``1 PC`` is the polymer."""
    return bool(_SEPARATE_PC.search(text or ""))


def _has_pla_plus(text: str) -> bool:
    return bool(_PLA_PLUS.search(text or ""))


def _variant_token(text: str, color: str) -> str:
    """A color that is only a number, or a short number on its own line."""
    named = str(color or "").strip()
    if re.fullmatch(r"\d{1,3}", named):
        return named
    for raw_line in (text or "").splitlines():
        token = raw_line.strip()
        if _VARIANT_LINE.fullmatch(token):
            return token
    if _RAINBOW_WORD.search(text or ""):
        match = re.search(r"\b(?:PLA|PETG|ABS|ASA|TPU)\b[^\d\n]{0,40}(\d{2,3})\b", text or "", re.I)
        if match:
            return match.group(1)
    return ""


def _color_name_from_line(line: str) -> str:
    text = re.sub(
        r"\b(PCTG|PETG|PLA|ABS|ASA|TPU|Nylon|PVA|PP|PC)\b",
        " ",
        line or "",
        flags=re.I,
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text or str(line or "").strip()


def _conflict_quote(text: str, line: str) -> str:
    for raw_line in (text or "").splitlines():
        if _PLA_PLUS.search(raw_line) and _SEPARATE_PC.search(raw_line):
            return raw_line.strip()[:160]
    for raw_line in (text or "").splitlines():
        if _PLA_PLUS.search(raw_line):
            return raw_line.strip()[:160]
    if line:
        return line
    if re.search(r"PLA\s*\+\s*2", text or "", re.I):
        return "PLA+ 2.0"
    return "PLA+"


def _rainbow_offer(inventory: Any, brand: str, variant: str) -> dict[str, Any] | None:
    """One shelf line of this brand, such as Transparent Rainbow, for a number that is not a color."""
    if inventory is None or not brand:
        return None
    sample: dict[str, Any] | None = None
    example = ""
    line = ""
    for product in inventory.products.values():
        if str(product.get("brand") or "").casefold() != brand.casefold():
            continue
        product_line = str(product.get("line") or "")
        if not _RAINBOW_WORD.search(product_line):
            continue
        number = str(product.get("variant") or product.get("color") or "").strip()
        if sample is None:
            sample = product
            line = product_line
        if re.fullmatch(r"\d{1,3}", number):
            sample = product
            line = product_line
            example = number
            break
    if sample is None:
        return None
    label = f"Rainbow {example}".strip() if example else "Rainbow"
    return {
        "field": "line",
        "prompt": f"gleiche Linie wie {label}?",
        "line": line,
        "color": _color_name_from_line(line),
        "color_hex": sample.get("color_hex") or "#B8A8C2",
        "density": sample.get("density") or 1.22,
        "material": sample.get("material") or "PLA",
        "variant": variant,
    }


def _prepare_scan(parsed: dict[str, Any], text: str, inventory: Any) -> dict[str, Any]:
    """Do not choose between PLA+ and PC, and do not treat a number as a color."""
    questions: list[dict[str, Any]] = []
    reading = text or ""
    conflict = _has_pla_plus(reading) and _separate_pc(reading)
    if conflict:
        line = str(parsed.get("line") or "").strip()
        if "pla" not in line.casefold():
            line = "PLA+ 2.0" if re.search(r"PLA\s*\+\s*2", reading, re.I) else "PLA+"
            parsed["line"] = line
        parsed["material"] = ""
        questions.append(
            {
                "field": "material",
                "prompt": "PLA+ oder PC?",
                "options": [
                    {"value": "PLA", "label": "PLA+"},
                    {"value": "PC", "label": "PC"},
                ],
                "quote": _conflict_quote(reading, str(parsed.get("line") or "")),
            }
        )
    variant = _variant_token(reading, str(parsed.get("color") or ""))
    if variant and not conflict:
        parsed["variant"] = variant
        if re.fullmatch(r"\d{1,3}", str(parsed.get("color") or "").strip()):
            parsed["color"] = ""
        line = str(parsed.get("line") or "").strip()
        material = str(parsed.get("material") or "").strip()
        if line.casefold() in {"", "pla", material.casefold()}:
            parsed["line"] = ""
    rainbow = bool(_RAINBOW_WORD.search(reading))
    if rainbow and not conflict and (parsed.get("brand") or re.search(r"\bPLA\b", reading, re.I)):
        if "rainbow" not in str(parsed.get("line") or "").casefold():
            parsed["line"] = "PLA Transparent Rainbow"
        if not parsed.get("material"):
            parsed["material"] = "PLA"
        if not str(parsed.get("color") or "").strip():
            parsed["color"] = "Transparent Rainbow"
        if variant:
            parsed["variant"] = variant
    offer = None
    if not conflict and (variant or rainbow):
        offer = _rainbow_offer(
            inventory,
            str(parsed.get("brand") or ""),
            variant or str(parsed.get("variant") or ""),
        )
        if offer:
            questions.append(offer)
    confirm = bool(conflict or variant or (rainbow and (parsed.get("brand") or re.search(r"\bPLA\b", reading, re.I))))
    return {
        "confirm": confirm,
        "block_catalog": conflict,
        "questions": questions,
        "variant": variant or str(parsed.get("variant") or ""),
    }


def apply_scan_question(product: dict[str, Any], question: dict[str, Any]) -> dict[str, Any]:
    """Copy a confirmed line, such as Transparent Rainbow, onto the draft."""
    updated = dict(product or {})
    if question.get("field") != "line":
        return updated
    updated["line"] = question.get("line") or updated.get("line") or ""
    updated["color"] = question.get("color") or updated.get("color") or ""
    updated["material"] = question.get("material") or updated.get("material") or ""
    if question.get("color_hex"):
        updated["color_hex"] = question.get("color_hex")
    if question.get("density") not in (None, ""):
        updated["density"] = question.get("density")
    updated["variant"] = question.get("variant") if question.get("variant") not in (None, "") else updated.get("variant") or ""
    updated["kind"] = filament_type(str(updated.get("line") or ""), str(updated.get("material") or ""))
    return updated


def _confirm_scan(
    parsed: dict[str, Any],
    explicit: str,
    codes: list[str],
    settled: dict[str, Any],
) -> dict[str, Any]:
    """A draft the user still has to confirm. Nothing is stored here."""
    raw_code = explicit or (codes[0] if codes else "")
    code = stored_identifier(raw_code) or ""
    nominal = parsed.get("nominal")
    try:
        weight = float(nominal) if nominal else 1000.0
    except (TypeError, ValueError):
        weight = 1000.0
    material = str(parsed.get("material") or "")
    line = str(parsed.get("line") or "")
    product = {
        "barcode": code,
        "brand": str(parsed.get("brand") or ""),
        "line": line,
        "material": material,
        "color": str(parsed.get("color") or ""),
        "color_hex": "#9E9E9E",
        "diameter": 1.75,
        "nominal_weight": weight,
        "density": 1.24,
        "source": "label",
        "variant": settled.get("variant") or "",
        "kind": filament_type(line, material) if line else "",
    }
    return {
        "status": "confirm",
        "source": "label",
        "code": code,
        "product": product,
        "parsed": parsed,
        "matches": [],
        "other_colors": [],
        "questions": settled.get("questions") or [],
        "variant": settled.get("variant") or "",
    }


def resolve_label(
    inventory: Any,
    index: dict[str, dict[str, Any]],
    products: list[dict[str, Any]],
    code: str = "",
    text: str = "",
    correct: bool = True,
) -> dict[str, Any]:
    """Resolve a box label and a spool label with the same steps.

    Order: exact code on the shelf, exact code in the catalog, then brand
    plus material and color for any vendor. A stray material word is not a
    match, and another brand is never a suggestion. Nothing is added here.
    """
    index, products = merge_snapmaker_articles(index, products)
    index, products = merge_sunlu_labels(index, products)
    explicit = (code or "").strip()
    body = text or ""
    reading = body
    if explicit and re.search(r"[A-Za-z]", explicit):
        reading = f"{explicit}\n{body}".strip()
    reading = _with_color_aliases(reading)

    def finish(outcome: dict[str, Any]) -> dict[str, Any]:
        outcome["text"] = body.strip()
        outcome["text_useful"] = text_has_product_tokens(body)
        return outcome

    def not_found(code: str, near: tuple[str, int] | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": "unknown",
            "code": code,
            "parsed": parsed,
            "matches": [],
            "truncated": False,
        }
        if near:
            payload["near_code"] = near[0]
            payload["near_distance"] = near[1]
        return finish(payload)

    codes: list[str] = []
    if explicit:
        codes.append(explicit)
        for found in extract_codes(explicit):
            if found not in codes:
                codes.append(found)
    for found in extract_codes(reading):
        if found not in codes:
            codes.append(found)
    parsed = parse_label_fields(reading, products) if reading else {
        "brand": "",
        "line": "",
        "material": "",
        "color": "",
        "grams": None,
    }
    if reading:
        _enrich_parsed(parsed, reading, products)
    if reading and _snapmaker_label(reading, codes, parsed):
        if not parsed["color"]:
            parsed["color"] = _article_color(reading)
        if not parsed["brand"]:
            parsed["brand"] = "Snapmaker"
    settled = _prepare_scan(parsed, reading, inventory) if reading else {
        "confirm": False,
        "block_catalog": False,
        "questions": [],
        "variant": "",
    }

    for raw in codes:
        spool = inventory.spool_from_code(raw) if inventory is not None else None
        if spool is not None:
            return finish({"status": "spool", "spool_id": spool["id"], "code": raw, "parsed": parsed})
        if spool_id_from_code(raw):
            return finish({"status": "missing_spool", "code": raw, "parsed": parsed})

    for raw in codes:
        product = inventory.find_product_by_barcode(raw) if inventory is not None else None
        if product is not None:
            return finish({"status": "known", "source": "inventory", "code": raw, "product": product, "parsed": parsed})

    deferred: dict[str, Any] | None = None
    if not settled["block_catalog"]:
        for raw in codes:
            item = lookup_item(index, raw)
            if item is None:
                continue
            bound = _known_product(inventory, item, raw, parsed)
            if bound.get("source") == "inventory":
                return finish(bound)
            deferred = bound
            break

    if deferred is not None:
        return finish(deferred)

    token = stored_identifier(explicit)
    named = bool(str(parsed.get("brand") or "") and (parsed.get("material") or parsed.get("color")))
    # A named label is already a product. A code that matched above is already a
    # published barcode, so a neighbor cannot rewrite 921495235855.
    if correct and not named and re.fullmatch(r"\d{12}", token or ""):
        pool = {item for item in _PHOTO_CODES}
        for key in index:
            if re.fullmatch(r"\d{12}", str(key)):
                pool.add(str(key))
        if inventory is not None:
            for product in inventory.products.values():
                extras = product.get("codes") or []
                for raw_code in (product.get("barcode"), *extras):
                    other = stored_identifier(str(raw_code or ""))
                    if re.fullmatch(r"\d{12}", other or ""):
                        pool.add(other)
        near = nearest_code(token, pool)
        if near is not None:
            corrected = resolve_label(
                inventory, index, products, code=near[0], text="", correct=False
            )
            if corrected.get("status") == "known" and not named:
                corrected["corrected_from"] = token
                corrected["near_code"] = near[0]
                corrected["near_distance"] = near[1]
                corrected["text"] = body.strip()
                corrected["text_useful"] = False
                return corrected
            pending_near = near
        else:
            pending_near = None
    else:
        pending_near = None

    if settled["confirm"]:
        return finish(_confirm_scan(parsed, explicit, codes, settled))

    identity = _identify_product(inventory, products, parsed, explicit, codes)
    if identity is not None:
        return finish(identity)

    # A real code with no brand is a miss. It is not a shelf of other brands.
    if token:
        return not_found(token, pending_near)

    if explicit and label_is_readable(explicit, body):
        return finish(
            {
                "status": "unknown",
                "code": explicit,
                "parsed": parsed,
                "matches": [],
                "truncated": False,
            }
        )
    return finish(
        {
            "status": "unread",
            "code": "",
            "parsed": parsed,
            "matches": [],
            "truncated": False,
        }
    )


def parse_csv(text: str) -> list[dict[str, str]]:
    """Parse one catalog CSV into row dictionaries."""
    return list(csv.DictReader(StringIO(text)))
