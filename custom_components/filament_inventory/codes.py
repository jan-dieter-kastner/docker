"""Barcode normalisation shared by the catalog and the inventory."""

from __future__ import annotations

import re

SPOOL_PREFIX = "FI:"
# AIM symbology identifier: "]" + format letter + modifier digit, e.g. ]E0, ]C1.
_AIM_PREFIX = re.compile(r"^\][A-Za-z]\d")


def _without_aim(raw: str) -> str:
    """Drop a leading AIM identifier so its modifier digit is not part of the code."""
    text = (raw or "").strip()
    match = _AIM_PREFIX.match(text)
    if not match:
        return text
    return text[match.end() :].strip()


def normalize_code(raw: str) -> str:
    """Return the lookup key for a scanned code.

    Spool labels keep the ``FI:`` prefix. Numeric barcodes lose spaces and
    leading zeros so a UPC-A scan matches an EAN-13 record and the reverse.
    """
    text = (raw or "").strip()
    if not text:
        return ""
    if text.upper().startswith(SPOOL_PREFIX):
        spool_id = text.split(":", 1)[1].strip().lower()
        return f"{SPOOL_PREFIX}{spool_id}"
    compact = text.replace(" ", "").replace("-", "").replace("_", "").replace(".", "")
    if compact.isdigit():
        return compact.lstrip("0") or "0"
    return compact.upper()


def lookup_keys(raw: str) -> list[str]:
    """Keys to try, in order, for a code a scanner just produced.

    ZXing's ``getText()`` is the decoded digits. UPC-A drops a leading zero.
    It does not add an AIM prefix such as ``]E0`` and it does not repeat the
    check digit. Hardware scanners and GS1 labels sometimes do, so those
    forms are accepted here as well: spaces, a leading zero, ``]E0``, and an
    ``01`` application identifier in front of a GTIN.
    """
    primary = normalize_code(raw)
    if not primary:
        return []
    if primary.startswith(SPOOL_PREFIX):
        return [primary]
    keys = [primary]
    payloads = [raw]
    stripped = _without_aim(raw)
    if stripped != (raw or "").strip():
        payloads.append(stripped)
        stripped_key = normalize_code(stripped)
        if stripped_key and stripped_key not in keys:
            keys.append(stripped_key)
    seen_digits: list[str] = []
    for payload in payloads:
        digits = "".join(character for character in payload if character.isdigit())
        if digits and digits not in seen_digits:
            seen_digits.append(digits)
    for digits in seen_digits:
        if len(digits) < 8:
            continue
        candidates = [digits, digits.lstrip("0")]
        if len(digits) >= 13:
            candidates.extend([digits[-13:], digits[-12:], digits[-13:].lstrip("0")])
        for candidate in candidates:
            if candidate and candidate not in keys:
                keys.append(candidate)
    return keys


def same_code(left: str, right: str) -> bool:
    """True when two readings are the same barcode, whatever the wrapper."""
    left_keys = lookup_keys(left)
    right_keys = lookup_keys(right)
    if not left_keys or not right_keys:
        return False
    return left_keys[0] in right_keys or right_keys[0] in left_keys


def spool_code(spool_id: str) -> str:
    """Return the label code that identifies one physical spool."""
    return f"{SPOOL_PREFIX}{spool_id}"


def spool_id_from_code(raw: str) -> str | None:
    """Return the spool id when the code is one of our labels."""
    normalized = normalize_code(raw)
    if not normalized.startswith(SPOOL_PREFIX):
        return None
    spool_id = normalized[len(SPOOL_PREFIX) :]
    return spool_id or None


_GTIN_LENGTHS = (8, 12, 13, 14)
_FSL_CODE = re.compile(r"F[ \t.\-]*SL(?:[ \t.\-_]+[A-Z0-9+]+)+", re.I)
_ASIN_CODE = re.compile(r"\bX00[A-Z0-9]{7,10}\b", re.I)
_SNAP_SKU = re.compile(r"(?<!\d)34\d{3}(?!\d)")
_LONG_DIGITS = re.compile(r"(?<!\d)(\d{12}|\d{13})(?!\d)")
_GTIN_DIGITS = re.compile(r"(?<!\d)(\d{8}|\d{12}|\d{13}|\d{14})(?!\d)")
_PRODUCT_TOKEN = re.compile(
    r"\b(?:sunlu|snapmaker|bambu|prusa|polymaker|esun|eryone|overture|hatchbox|"
    r"pla|petg|abs|asa|tpu|pctg|nylon|pva)\b",
    re.I,
)
_FSL_EXACT = re.compile(r"F-SL(?:-[A-Z0-9_+]+)+", re.I)


def gtin_checksum_ok(digits: str) -> bool:
    """True for an EAN-8, UPC-A, EAN-13, or GTIN-14 whose check digit matches."""
    if not digits.isdigit() or len(digits) not in _GTIN_LENGTHS:
        return False
    body, check = digits[:-1], int(digits[-1])
    total = 0
    for index, character in enumerate(reversed(body)):
        total += int(character) * (3 if index % 2 == 0 else 1)
    return (10 - (total % 10)) % 10 == check


def stored_identifier(raw: str) -> str:
    """A barcode or published id worth keeping. OCR noise such as ``Brag`` is not."""
    text = (raw or "").strip()
    if not text or "\n" in text or len(text) > 48 or text.upper().startswith(SPOOL_PREFIX):
        return ""
    compact = re.sub(r"[\s.]+", "", text).upper()
    if _FSL_EXACT.fullmatch(compact):
        return compact
    if re.fullmatch(r"X00[A-Z0-9]{7,10}", compact):
        return compact
    for key in lookup_keys(text):
        if re.fullmatch(r"34\d{3}", key):
            return key
        if re.fullmatch(r"\d{12}|\d{13}|\d{14}", key):
            return key
        if re.fullmatch(r"\d{8}", key) and gtin_checksum_ok(key):
            return key
    return ""


def text_has_product_tokens(text: str) -> bool:
    """True when OCR contains a brand, a material, or a published id worth showing."""
    blob = text or ""
    if _PRODUCT_TOKEN.search(blob) or _FSL_CODE.search(blob) or _ASIN_CODE.search(blob):
        return True
    if _SNAP_SKU.search(blob) or _LONG_DIGITS.search(blob):
        return True
    return False


def label_is_readable(code: str = "", text: str = "") -> bool:
    """True when a scan has a real code or real product words.

    A checksum, a known id, a 12- or 13-digit code, or a token such as SUNLU,
    PLA, or PETG counts. ``Brag`` plus noise does not.
    """
    blob = f"{code or ''}\n{text or ''}"
    if stored_identifier(code or ""):
        return True
    if text_has_product_tokens(blob):
        return True
    for match in _GTIN_DIGITS.finditer(blob):
        if gtin_checksum_ok(match.group(1)):
            return True
    stripped = _without_aim(code or "")
    if stripped and stripped != (code or "").strip():
        return label_is_readable(stripped, "")
    return False


def nearest_code(raw: str, pool: set[str] | list[str], *, max_distance: int = 2) -> tuple[str, int] | None:
    """One equal-length neighbor, only when it is clearly closer than every other.

    Used for a 12-digit misread such as ``921743394409`` beside ``921743394408``.
    A tie, or a second code almost as close, is not a match. A code that is
    itself a published barcode is never rewritten onto a neighbor.
    """
    digits = stored_identifier(raw)
    if not re.fullmatch(r"\d{12}", digits or ""):
        return None
    ranked: list[tuple[int, str]] = []
    seen: set[str] = set()
    for candidate in pool:
        other = stored_identifier(str(candidate or "")) or str(candidate or "")
        if not re.fullmatch(r"\d{12}", other) or other in seen:
            continue
        seen.add(other)
        if other == digits:
            continue
        distance = sum(left != right for left, right in zip(digits, other))
        if distance <= max_distance + 2:
            ranked.append((distance, other))
    if not ranked:
        return None
    ranked.sort()
    best_distance, best = ranked[0]
    if best_distance > max_distance:
        return None
    if sum(1 for distance, _code in ranked if distance == best_distance) != 1:
        return None
    rest = [distance for distance, _code in ranked if distance > best_distance]
    if rest and rest[0] < best_distance + 2:
        return None
    return best, best_distance
