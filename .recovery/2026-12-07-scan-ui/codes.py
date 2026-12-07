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
    compact = text.replace(" ", "").replace("-", "")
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
