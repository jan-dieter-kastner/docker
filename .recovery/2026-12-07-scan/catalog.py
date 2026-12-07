"""Build a barcode index and a searchable product list from Open Filament Database tables."""

from __future__ import annotations

import csv
import re
from io import StringIO
from typing import Any

from .codes import lookup_keys, normalize_code, spool_id_from_code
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


def search_products(products: list[dict[str, Any]], query: str, limit: int = 30) -> dict[str, Any]:
    """Find catalog filaments by brand, line, material, and color.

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
            str(product.get(field) or "") for field in ("brand", "line", "material", "color", "kind")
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
        if _contains_phrase(folded, brand):
            score += 10
        if _contains_phrase(folded, color):
            score += 8
        if _contains_phrase(folded, line):
            score += 7
        if _contains_phrase(folded, material):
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
        compact = re.sub(r"\D", "", match.group(0))
        if len(compact) in (12, 13, 14):
            add(compact)
    for match in _SNAP_SKU.finditer(text or ""):
        add(match.group(1))
    return found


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
        if name.casefold() == "unknown":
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


def _known_product(
    inventory: Any,
    product: dict[str, Any],
    code: str,
    parsed: dict[str, Any],
) -> dict[str, Any]:
    barcode = str(product.get("barcode") or code or "")
    existing = inventory.find_product_by_barcode(barcode) if inventory is not None and barcode else None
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


def resolve_label(
    inventory: Any,
    index: dict[str, dict[str, Any]],
    products: list[dict[str, Any]],
    code: str = "",
    text: str = "",
) -> dict[str, Any]:
    """Resolve a box label and a spool label with the same steps.

    Order: exact code in this inventory, exact code in the catalog article
    index (published GTINs and shipped Snapmaker SKUs), then brand plus line
    plus color. Several text hits stay a list. Nothing is added here.
    """
    index, products = merge_snapmaker_articles(index, products)
    explicit = (code or "").strip()
    body = text or ""

    def finish(outcome: dict[str, Any]) -> dict[str, Any]:
        outcome["text"] = body.strip()
        return outcome

    codes: list[str] = []
    if explicit:
        codes.append(explicit)
    for found in extract_codes(body):
        if found not in codes:
            codes.append(found)
    parsed = parse_label_fields(body, products) if body else {
        "brand": "",
        "line": "",
        "material": "",
        "color": "",
        "grams": None,
    }
    if body and _snapmaker_label(body, codes, parsed):
        if not parsed["color"]:
            parsed["color"] = _article_color(body)
        if not parsed["brand"]:
            parsed["brand"] = "Snapmaker"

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

    for raw in codes:
        item = lookup_item(index, raw)
        if item is not None:
            return finish(_known_product(inventory, item, raw, parsed))

    snap_query = " ".join(part for part in (parsed["brand"], parsed["line"], parsed["color"]) if part)
    if parsed["brand"] == "Snapmaker" and (parsed["line"] or parsed["color"]):
        ranked = search_products(products, snap_query, limit=_CANDIDATE_LIMIT)
        found = ranked["matches"]
        if len(found) == 1 and not ranked["truncated"]:
            return finish(_known_product(inventory, found[0], explicit or str(found[0].get("barcode") or ""), parsed))
        if found:
            return finish(
                {
                    "status": "candidates",
                    "code": explicit or (codes[0] if codes else ""),
                    "matches": [_public_product(item) for item in found],
                    "truncated": ranked["truncated"],
                    "parsed": parsed,
                }
            )

    query = body.strip()
    if not query:
        query = " ".join(
            part for part in (parsed["brand"], parsed["line"], parsed["color"], parsed["material"]) if part
        )
    ranked = rank_products(products, query) if query else {"matches": [], "truncated": False}
    matches = [_public_product(item) for item in ranked["matches"]]
    wanted = str(parsed.get("color") or "").strip()
    if wanted:
        colored = [item for item in matches if _contains_phrase(str(item.get("color") or "").casefold(), wanted)]
        if colored:
            matches = colored
    if matches:
        return finish(
            {
                "status": "candidates",
                "code": explicit or (codes[0] if codes else ""),
                "matches": matches[:_CANDIDATE_LIMIT],
                "truncated": ranked["truncated"] or len(matches) > _CANDIDATE_LIMIT,
                "parsed": parsed,
            }
        )
    return finish(
        {
            "status": "unknown",
            "code": explicit or (codes[0] if codes else ""),
            "parsed": parsed,
            "matches": [],
            "truncated": False,
        }
    )


def parse_csv(text: str) -> list[dict[str, str]]:
    """Parse one catalog CSV into row dictionaries."""
    return list(csv.DictReader(StringIO(text)))
