"""Barcode, catalog, and inventory rules. These tests do not import Home Assistant."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "filament_inventory"
pkg = types.ModuleType("filament_inventory")
pkg.__path__ = [str(ROOT)]
pkg.__package__ = "filament_inventory"
sys.modules["filament_inventory"] = pkg

from filament_inventory.catalog import (  # noqa: E402
    apply_scan_question,
    build_catalog,
    build_index,
    filament_type,
    label_consistent,
    lookup_item,
    resolve_label,
    search_products,
)
from filament_inventory.inventory import spool_name  # noqa: E402
from filament_inventory.printer import deduction_plan, meter_deltas, slot_disagrees, warning_lines  # noqa: E402
from filament_inventory.codes import (  # noqa: E402
    label_is_readable,
    lookup_keys,
    nearest_code,
    normalize_code,
    same_code,
    spool_code,
    stored_identifier,
)
from filament_inventory.inventory import Inventory, InventoryError  # noqa: E402
from filament_inventory.skus import article_records, import_photo_stock, load_photo_skus  # noqa: E402


BRANDS = [{"id": "b1", "name": "Bambu Lab"}]
FILAMENTS = [
    {
        "id": "f1",
        "brand_id": "b1",
        "name": "PLA Basic",
        "material": "PLA",
        "density": "1.24",
    }
]
VARIANTS = [{"id": "v1", "filament_id": "f1", "name": "Black", "color_hex": "#000000"}]
SIZES = [
    {
        "id": "s1",
        "variant_id": "v1",
        "gtin": "06975337038207",
        "article_number": "10101",
        "barcode_identifier": "",
        "filament_weight": "1000",
        "diameter": "1.75",
        "empty_spool_weight": "210",
    }
]


class CodesTest(unittest.TestCase):
    def test_numeric_codes_drop_leading_zeros(self):
        self.assertEqual(normalize_code("06975337038207"), "6975337038207")
        self.assertEqual(normalize_code("6975 3370 38207"), "6975337038207")

    def test_spool_label_is_not_treated_as_a_product(self):
        self.assertEqual(normalize_code("fi:AbC12345"), "FI:abc12345")
        self.assertEqual(lookup_keys("FI:AbC12345"), ["FI:abc12345"])

    def test_long_scanner_output_also_tries_the_last_13_digits(self):
        keys = lookup_keys("0106975337038207")
        self.assertIn("6975337038207", keys)

    def test_real_sunlu_ean_keeps_scanner_wrappers(self):
        # 6933582323349 is the Open Filament Database GTIN for SUNLU ABS Beige, 1 kg.
        code = "6933582323349"
        for raw in (code, "6933 5823 23349", "06933582323349", "]E06933582323349", "(01)06933582323349"):
            self.assertIn(code, lookup_keys(raw))
        self.assertTrue(same_code("]E06933582323349", code))
        self.assertFalse(same_code(code, "6933582310158"))

    def test_code128_aim_prefix_does_not_swallow_a_short_sku(self):
        self.assertIn("34071", lookup_keys("]C134071"))
        self.assertTrue(same_code("]C134071", "34071"))


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.index, self.stats = build_index(BRANDS, FILAMENTS, VARIANTS, SIZES)

    def test_gtin_joins_to_brand_material_and_color(self):
        item = lookup_item(self.index, "6975337038207")
        self.assertIsNotNone(item)
        self.assertEqual(item["brand"], "Bambu Lab")
        self.assertEqual(item["material"], "PLA")
        self.assertEqual(item["color"], "Black")
        self.assertEqual(item["nominal_weight"], 1000)
        self.assertEqual(item["color_hex"], "#000000")
        self.assertGreater(self.stats["gtin"], 0)

    def test_article_number_finds_the_same_filament(self):
        item = lookup_item(self.index, "10101")
        self.assertEqual(item["brand"], "Bambu Lab")
        self.assertEqual(item["color"], "Black")

    def test_ean_upc_and_sku_hit_the_same_index(self):
        sizes = [
            {
                "id": "s-ean",
                "variant_id": "v1",
                "gtin": "",
                "ean": "06975337038207",
                "upc": "697533703820",
                "article_number": "A-101",
                "sku": "SKU101",
                "barcode_identifier": "",
                "filament_weight": "1000",
                "diameter": "1.75",
                "empty_spool_weight": "210",
            }
        ]
        index, products, stats = build_catalog(BRANDS, FILAMENTS, VARIANTS, sizes)
        self.assertEqual(len(products), 1)
        self.assertGreater(stats["ean"], 0)
        self.assertGreater(stats["upc"], 0)
        for raw in ("6975337038207", "06975337038207", "697533703820", "A-101", "SKU101"):
            item = lookup_item(index, raw)
            self.assertIsNotNone(item, raw)
            self.assertEqual(item["brand"], "Bambu Lab")
            self.assertEqual(item["color"], "Black")
            self.assertEqual(item["kind"], "PLA")


class InventoryTest(unittest.TestCase):
    def test_same_barcode_does_not_create_a_second_product(self):
        inventory = Inventory()
        first = inventory.add_product(
            {"barcode": "4006381333931", "brand": "Prusa", "material": "PETG", "color": "Orange", "nominal_weight": 1000}
        )
        again = inventory.add_product(
            {"barcode": "4006381333931", "brand": "Other", "material": "PLA", "color": "Black", "nominal_weight": 800}
        )
        self.assertEqual(first["id"], again["id"])
        self.assertEqual(len(inventory.products), 1)

    def test_spool_label_changes_that_roll_only(self):
        inventory = Inventory()
        product = inventory.add_product(
            {"barcode": "4006381333931", "brand": "Prusa", "material": "PETG", "color": "Orange", "nominal_weight": 1000}
        )
        spool = inventory.add_spool(product["id"], 1000)
        found = inventory.spool_from_code(spool_code(spool["id"]).lower())
        self.assertEqual(found["id"], spool["id"])
        updated, previous = inventory.set_remaining(spool["id"], 640)
        self.assertEqual(previous, 1000)
        self.assertEqual(updated["remaining_weight"], 640)

    def test_use_length_converts_millimeters_with_density(self):
        inventory = Inventory()
        product = inventory.add_product(
            {
                "brand": "Generic",
                "material": "PLA",
                "color": "White",
                "nominal_weight": 1000,
                "diameter": 1.75,
                "density": 1.24,
            }
        )
        spool = inventory.add_spool(product["id"], 1000)
        grams = inventory.grams_from_length(spool["id"], 1000)
        self.assertEqual(grams, 3.0)
        updated, previous, used = inventory.use_length(spool["id"], 1000)
        self.assertEqual(previous, 1000)
        self.assertEqual(used, grams)
        self.assertEqual(updated["remaining_weight"], 997.0)

    def test_to_order_ignores_a_product_that_still_has_a_heavy_spool(self):
        inventory = Inventory()
        product = inventory.add_product(
            {"brand": "Polymaker", "material": "PLA", "color": "Black", "nominal_weight": 1000}
        )
        inventory.add_spool(product["id"], 40)
        full = inventory.add_spool(product["id"], 900)
        self.assertEqual(inventory.to_order(200), [])
        inventory.set_archived(full["id"], True)
        ordered = inventory.to_order(200)
        self.assertEqual(len(ordered), 1)
        self.assertEqual(ordered[0]["color"], "Black")

    def test_loaded_spool_is_the_default_for_usage(self):
        inventory = Inventory()
        product = inventory.add_product(
            {"brand": "Polymaker", "material": "PLA", "color": "Black", "nominal_weight": 1000}
        )
        spool = inventory.add_spool(product["id"], 500)
        with self.assertRaises(InventoryError):
            inventory.resolve_spool_id(None)
        inventory.set_loaded(spool["id"])
        self.assertEqual(inventory.resolve_spool_id(None), spool["id"])

    def test_low_crossing_happens_once(self):
        inventory = Inventory()
        self.assertTrue(inventory.crossed_low(250, 180, 200))
        self.assertFalse(inventory.crossed_low(180, 100, 200))

    def test_saved_barcode_matches_the_next_plain_scan(self):
        inventory = Inventory()
        saved = inventory.add_product(
            {
                "barcode": "]E06933582323349",
                "brand": "SUNLU",
                "material": "ABS",
                "color": "Beige",
                "nominal_weight": 1000,
            }
        )
        found = inventory.find_product_by_barcode("6933582323349")
        self.assertEqual(found["id"], saved["id"])
        self.assertEqual(found["color"], "Beige")


# Rows copied from the Open Filament Database CSVs. Snapmaker publishes no GTIN.
OFD_BRANDS = [
    {"id": "1d35f140-7cba-5fa4-9bb6-9e3eb2fd95c6", "name": "SUNLU"},
    {"id": "a503604f-d3f1-592c-afb9-0f97a6ed519c", "name": "Snapmaker"},
]
OFD_FILAMENTS = [
    {
        "id": "94c39371-7d69-566c-8ec9-492f5f554ec9",
        "brand_id": "1d35f140-7cba-5fa4-9bb6-9e3eb2fd95c6",
        "name": "ABS",
        "material": "ABS",
        "density": "1.02",
    },
    {
        "id": "e65c2716-eef7-5523-b4bd-3dfe962a2f2a",
        "brand_id": "a503604f-d3f1-592c-afb9-0f97a6ed519c",
        "name": "Matte PLA",
        "material": "PLA",
        "density": "1.31",
    },
]
OFD_VARIANTS = [
    {
        "id": "0cd743e9-1445-5bd3-8b2a-2e263a011161",
        "filament_id": "94c39371-7d69-566c-8ec9-492f5f554ec9",
        "name": "Beige",
        "color_hex": "#EAD8AB",
    },
    {
        "id": "977726ff-40b5-5716-8dca-0afdc526116d",
        "filament_id": "e65c2716-eef7-5523-b4bd-3dfe962a2f2a",
        "name": "Ash Grey",
        "color_hex": "#485155",
    },
    {
        "id": "eba5b291-8e00-5933-a05f-d01d5a6310e6",
        "filament_id": "e65c2716-eef7-5523-b4bd-3dfe962a2f2a",
        "name": "Carbon Black",
        "color_hex": "#000000",
    },
]
OFD_SIZES = [
    {
        "id": "2c1d2acd-1a37-50a3-97c4-4ede308d11ea",
        "variant_id": "0cd743e9-1445-5bd3-8b2a-2e263a011161",
        "gtin": "6933582323349",
        "article_number": "",
        "barcode_identifier": "",
        "filament_weight": "1000",
        "diameter": "1.75",
        "empty_spool_weight": "",
    },
    {
        "id": "5695bab0-032b-5c50-9929-281f8ba206d7",
        "variant_id": "977726ff-40b5-5716-8dca-0afdc526116d",
        "gtin": "",
        "article_number": "",
        "barcode_identifier": "",
        "filament_weight": "1000",
        "diameter": "1.75",
        "empty_spool_weight": "",
    },
    {
        "id": "9c9f7958-e5d2-5104-a324-8d54c240bdbf",
        "variant_id": "eba5b291-8e00-5933-a05f-d01d5a6310e6",
        "gtin": "",
        "article_number": "",
        "barcode_identifier": "",
        "filament_weight": "1000",
        "diameter": "1.75",
        "empty_spool_weight": "",
    },
]


class OpenFilamentDatabaseTest(unittest.TestCase):
    def setUp(self):
        self.index, self.products, _stats = build_catalog(OFD_BRANDS, OFD_FILAMENTS, OFD_VARIANTS, OFD_SIZES)

    def test_published_sunlu_gtin_identifies_color(self):
        item = lookup_item(self.index, "]E0 6933582323349")
        self.assertEqual(item["brand"], "SUNLU")
        self.assertEqual(item["material"], "ABS")
        self.assertEqual(item["color"], "Beige")
        self.assertEqual(item["nominal_weight"], 1000)
        self.assertEqual(item["color_hex"], "#EAD8AB")

    def test_snapmaker_has_no_barcode_but_can_be_picked(self):
        self.assertIsNone(lookup_item(self.index, "LOCAL-UNKNOWN-1"))
        for query in ("snapmaker", "SNAPMAKER", "Snapmaker"):
            found = search_products(self.products, query)
            colors = {item["color"] for item in found["matches"]}
            self.assertEqual(colors, {"Ash Grey", "Carbon Black"})
            self.assertTrue(all(item["barcode"] == "" for item in found["matches"]))
        self.assertEqual(search_products(self.products, "snapmaker u1")["matches"], [])
        beige = search_products(self.products, "sunlu beige abs")
        self.assertEqual(beige["matches"][0]["color"], "Beige")
        self.assertEqual(beige["matches"][0]["barcode"], "6933582323349")
        narrow = search_products(self.products, "snapmaker", limit=1)
        self.assertEqual(len(narrow["matches"]), 1)
        self.assertTrue(narrow["truncated"])

    def test_picked_catalog_color_keeps_the_scanned_code(self):
        chosen = dict(search_products(self.products, "snapmaker ash grey")["matches"][0])
        self.assertEqual(chosen["brand"], "Snapmaker")
        self.assertEqual(chosen["color"], "Ash Grey")
        chosen["barcode"] = "LOCAL-UNKNOWN-1"
        inventory = Inventory()
        inventory.add_product(chosen)
        found = inventory.find_product_by_barcode("local-unknown-1")
        self.assertEqual(found["brand"], "Snapmaker")
        self.assertEqual(found["material"], "PLA")
        self.assertEqual(found["color"], "Ash Grey")
        self.assertEqual(found["nominal_weight"], 1000)
        self.assertIsNone(lookup_item(self.index, "LOCAL-UNKNOWN-1"))

    def test_sunlu_text_ranks_beige_and_snapmaker_sku_is_an_article(self):
        inventory = Inventory()
        outcome = resolve_label(
            inventory,
            self.index,
            self.products,
            code="",
            text="SUNLU ABS\nColour: Beige\n1.75 mm",
        )
        self.assertIn(outcome["status"], ("known", "candidates"))
        ranked = outcome["product"] if outcome.get("product") else outcome["matches"][0]
        self.assertEqual(ranked["brand"], "SUNLU")
        self.assertEqual(ranked["color"], "Beige")
        self.assertEqual(ranked["material"], "ABS")
        self.assertEqual(outcome["parsed"]["brand"], "SUNLU")
        self.assertEqual(outcome["parsed"]["color"], "Beige")
        self.assertEqual(outcome["text"], "SUNLU ABS\nColour: Beige\n1.75 mm")
        sunlu = resolve_label(inventory, self.index, self.products, code="6933582323349")
        self.assertEqual(sunlu["status"], "known")
        self.assertEqual(sunlu["source"], "catalog")
        self.assertEqual(sunlu["product"]["brand"], "SUNLU")
        self.assertEqual(sunlu["product"]["color"], "Beige")
        self.assertNotIn("34158", self.index)
        household = resolve_label(inventory, self.index, self.products, code="34158")
        self.assertEqual(household["status"], "known")
        self.assertEqual(household["source"], "catalog")
        self.assertEqual(household["product"]["brand"], "Snapmaker")
        self.assertEqual(household["product"]["line"], "PETG HF")
        self.assertEqual(household["product"]["color"], "White")
        self.assertEqual(household["product"]["barcode"], "34158")
        self.assertTrue(any(str(row.get("sku")) == "34158" for row in load_photo_skus()))

    def test_ocr_text_finds_a_snapmaker_sku_already_in_stock(self):
        inventory = Inventory()
        text = "SKU\n34158\nWhite\n1.75mm +/-0.02mm"
        first = resolve_label(inventory, self.index, self.products, text=text)
        self.assertEqual(first["status"], "known")
        self.assertEqual(first["source"], "catalog")
        self.assertEqual(first["product"]["barcode"], "34158")
        self.assertEqual(first["product"]["brand"], "Snapmaker")
        self.assertIn("34158", first["text"])
        saved = inventory.add_product(first["product"])
        inventory.add_spool(saved["id"], 640)
        again = resolve_label(inventory, self.index, self.products, text=text)
        self.assertEqual(again["status"], "known")
        self.assertEqual(again["source"], "inventory")
        self.assertEqual(again["product"]["id"], saved["id"])
        bare = resolve_label(inventory, self.index, self.products, text="printed 34071 on the kraft label")
        self.assertEqual(bare["status"], "known")
        self.assertEqual(bare["product"]["barcode"], "34071")
        self.assertEqual(bare["product"]["color"], "Pink")
        self.assertEqual(bare["product"]["brand"], "Snapmaker")

    def test_line_and_color_find_snapmaker_when_the_sku_is_missed(self):
        text = "Matte PLA\nColor\nLime Green\nPrint Speed 190-300 mm/s"
        outcome = resolve_label(Inventory(), self.index, self.products, text=text)
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "catalog")
        self.assertEqual(outcome["product"]["brand"], "Snapmaker")
        self.assertEqual(outcome["product"]["line"], "Matte PLA")
        self.assertEqual(outcome["product"]["color"], "Lime Green")
        self.assertEqual(outcome["product"]["barcode"], "34093")
        missed = resolve_label(Inventory(), self.index, self.products, text="kraft smear qqqzzz")
        self.assertEqual(missed["status"], "unread")
        self.assertEqual(missed["text"], "kraft smear qqqzzz")
        self.assertEqual(missed["matches"], [])
        self.assertEqual(missed["code"], "")

    def test_spool_ean_uses_the_same_index_as_the_box(self):
        inventory = Inventory()
        text = "Spool label\nEAN 6933 5823 23349\nSUNLU"
        outcome = resolve_label(inventory, self.index, self.products, code="", text=text)
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "catalog")
        self.assertEqual(outcome["product"]["color"], "Beige")
        self.assertEqual(outcome["product"]["kind"], "ABS")

    def test_inventory_code_wins_before_the_catalog(self):
        inventory = Inventory()
        saved = inventory.add_product(
            {
                "barcode": "6933582323349",
                "brand": "Kept locally",
                "line": "ABS",
                "material": "ABS",
                "color": "Beige",
                "nominal_weight": 1000,
            }
        )
        outcome = resolve_label(inventory, self.index, self.products, code="]E06933582323349")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "inventory")
        self.assertEqual(outcome["product"]["id"], saved["id"])
        self.assertEqual(outcome["product"]["brand"], "Kept locally")

    def test_aim_wrapped_sku_and_embedded_sku_resolve(self):
        inventory = Inventory()
        wrapped = resolve_label(inventory, self.index, self.products, code="]C134071")
        self.assertEqual(wrapped["status"], "known")
        self.assertEqual(wrapped["product"]["barcode"], "34071")
        self.assertEqual(wrapped["product"]["color"], "Pink")
        embedded = resolve_label(inventory, self.index, self.products, code="SKU 34071 1000g")
        self.assertEqual(embedded["status"], "known")
        self.assertEqual(embedded["product"]["barcode"], "34071")

    def test_catalog_gtin_finds_the_shelf_row_stored_under_another_code(self):
        inventory = Inventory()
        saved = inventory.add_product(
            {
                "barcode": "X00SHELFASIN",
                "brand": "SUNLU",
                "line": "ABS",
                "material": "ABS",
                "color": "Beige",
                "nominal_weight": 1000,
            }
        )
        outcome = resolve_label(inventory, self.index, self.products, code="6933582323349")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "inventory")
        self.assertEqual(outcome["product"]["id"], saved["id"])
        self.assertEqual(outcome["product"]["barcode"], "X00SHELFASIN")
        second = inventory.add_product(
            {
                "barcode": "X00OTHERASIN",
                "brand": "SUNLU",
                "line": "ABS",
                "material": "ABS",
                "color": "Beige",
                "nominal_weight": 1000,
            }
        )
        ambiguous = resolve_label(inventory, self.index, self.products, code="6933582323349")
        self.assertEqual(ambiguous["status"], "known")
        self.assertEqual(ambiguous["source"], "catalog")
        self.assertNotEqual(ambiguous["product"].get("id"), saved["id"])
        self.assertNotEqual(ambiguous["product"].get("id"), second["id"])

    def test_sunlu_end_label_barcode_and_photo_text_name_the_catalog_color(self):
        inventory = Inventory()
        fog = resolve_label(inventory, self.index, self.products, code="921743394408")
        self.assertEqual(fog["status"], "known")
        self.assertEqual(fog["source"], "catalog")
        self.assertEqual(fog["product"]["brand"], "SUNLU")
        self.assertEqual(fog["product"]["line"], "PLA")
        self.assertEqual(fog["product"]["color"], "Transparent Blue")
        klein = resolve_label(
            inventory,
            self.index,
            self.products,
            code="",
            text="SUNLU Refill Filament\nPLA克莱因蓝 1KG\nF-SL-PLA-PLA-KB-1-N-CD",
        )
        self.assertEqual(klein["status"], "known")
        self.assertEqual(klein["product"]["color"], "Klein Blue")
        self.assertEqual(klein["product"]["material"], "PLA")
        saved = inventory.add_product(
            {
                "barcode": "X00KLEINASIN",
                "brand": "SUNLU",
                "line": "PLA",
                "material": "PLA",
                "color": "Klein Blue",
                "nominal_weight": 1000,
            }
        )
        owned = resolve_label(inventory, self.index, self.products, code="921576217139")
        self.assertEqual(owned["status"], "known")
        self.assertEqual(owned["source"], "inventory")
        self.assertEqual(owned["product"]["id"], saved["id"])

    def test_typed_sunlu_name_finds_the_shelf_row(self):
        inventory = Inventory()
        beige = inventory.add_product(
            {
                "barcode": "X002C2PQAV",
                "brand": "SUNLU",
                "line": "PLA+",
                "material": "PLA",
                "color": "Beige",
                "nominal_weight": 1000,
            }
        )
        inventory.add_product(
            {
                "barcode": "X0029TMXHV",
                "brand": "SUNLU",
                "line": "High Speed PLA+",
                "material": "PLA",
                "color": "White",
                "nominal_weight": 1000,
            }
        )
        outcome = resolve_label(inventory, self.index, self.products, code="SUNLU PLA+ Beige")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "inventory")
        self.assertEqual(outcome["product"]["id"], beige["id"])
        several = resolve_label(inventory, self.index, self.products, code="SUNLU PLA")
        self.assertEqual(several["status"], "known")
        self.assertNotEqual(several.get("source"), "inventory")
        self.assertEqual(several["product"]["brand"], "SUNLU")
        self.assertEqual(several["product"]["material"], "PLA")
        self.assertFalse(several["product"].get("color"))
        self.assertEqual(several.get("matches") or [], [])
        colors = {item["color"] for item in several.get("other_colors") or []}
        self.assertEqual(colors, {"Beige", "White"})
        self.assertTrue(all(item.get("id") and str(item.get("brand") or "").casefold() == "sunlu" for item in several["other_colors"]))

    def test_missing_brand_is_not_invented(self):
        inventory = Inventory()
        outcome = resolve_label(
            inventory,
            self.index,
            self.products,
            code="LOCAL-UNKNOWN-9",
            text="TotallyUnknown Magenta PLA 1.75mm",
        )
        self.assertEqual(outcome["status"], "unknown")
        self.assertEqual(outcome["parsed"]["brand"], "")
        self.assertEqual(outcome["parsed"]["material"], "PLA")
        self.assertEqual(outcome["code"], "LOCAL-UNKNOWN-9")

    def test_confirmed_code_is_what_the_next_scan_finds(self):
        found = resolve_label(Inventory(), self.index, self.products, text="sunlu beige abs")
        chosen = dict(found["product"] if found.get("product") else found["matches"][0])
        chosen["barcode"] = "SPOOL-SKU-77"
        inventory = Inventory()
        inventory.add_product(chosen)
        again = resolve_label(inventory, self.index, self.products, code="spool-sku-77")
        self.assertEqual(again["status"], "known")
        self.assertEqual(again["source"], "inventory")
        self.assertEqual(again["product"]["color"], "Beige")

    def test_brag_and_garbage_is_unread_and_binds_nothing(self):
        inventory = Inventory()
        for color in ("Beige", "White", "Green", "Pink"):
            product = inventory.add_product(
                {
                    "barcode": f"X00BRAG{color[:3].upper()}",
                    "brand": "SUNLU",
                    "line": "PLA",
                    "material": "PLA",
                    "color": color,
                    "nominal_weight": 1000,
                }
            )
            inventory.add_spool(product["id"], 1000)
        products = list(self.products) + [
            {"brand": "FilamentPM", "line": "PETG", "material": "PETG", "color": "Re", "barcode": "", "nominal_weight": 1000}
        ]
        text = "WIRY SEER TF\nSL, RE MeL\nWy 2 Te EAN ty\nPANEER SATAY Brag noise"
        self.assertFalse(label_is_readable("Brag", text))
        before = (len(inventory.products), len(inventory.spools))
        outcome = resolve_label(inventory, self.index, self.products, code="Brag", text=text)
        # The extra color is only there so a bad rank would have something to return.
        ranked = resolve_label(inventory, self.index, products, code="Brag", text=text)
        self.assertEqual(outcome["status"], "unread")
        self.assertEqual(ranked["status"], "unread")
        self.assertEqual(outcome["matches"], [])
        self.assertEqual(ranked["matches"], [])
        self.assertEqual(outcome["code"], "")
        self.assertNotIn("product", outcome)
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)
        self.assertTrue(all("Brag" not in str(item.get("barcode")) for item in inventory.products.values()))
        self.assertTrue(all(not item.get("codes") for item in inventory.products.values()))

    def test_porcelain_white_code_is_not_rewritten(self):
        inventory = Inventory()
        for color in ("Beige", "White", "Green"):
            product = inventory.add_product(
                {
                    "barcode": f"X00NEAR{color[:3].upper()}",
                    "brand": "SUNLU",
                    "line": "PLA+",
                    "material": "PLA",
                    "color": color,
                    "nominal_weight": 1000,
                }
            )
            inventory.add_spool(product["id"], 800)
        text = "Ve :\nWIRY SEER TF\nJN Frac sist\nRE AL noise without a brand"
        before = (len(inventory.products), len(inventory.spools))
        outcome = resolve_label(inventory, self.index, self.products, code="921495235855", text=text)
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["product"]["brand"], "SUNLU")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(outcome["product"]["line"], "PLA+ 2.0")
        self.assertEqual(outcome["product"]["color"], "Ceramic White")
        self.assertNotIn("near_code", outcome)
        self.assertNotIn("corrected_from", outcome)
        self.assertNotEqual(outcome.get("code"), "921496235655")
        self.assertNotEqual(outcome.get("near_code"), "921496235655")
        self.assertEqual(outcome.get("matches") or [], [])
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)
        self.assertIsNone(inventory.find_product_by_barcode("921495235855"))
        self.assertFalse(any(item.get("codes") for item in inventory.products.values()))
        self.assertEqual(stored_identifier("Brag"), "")
        # The old two-digit neighbor is not a product, and a label that already
        # names porcelain white is not pulled onto it.
        named = resolve_label(
            inventory,
            self.index,
            self.products,
            code="921496235655",
            text="SUNLU\nPLA+2.0瓷白色C\nF-SL-PLA-PLA+2-CM-1-RS_B-CD",
        )
        self.assertEqual(named["status"], "known")
        self.assertEqual(named["product"]["brand"], "SUNLU")
        self.assertEqual(named["product"]["color"], "Ceramic White")
        self.assertEqual(named["product"]["line"], "PLA+ 2.0")
        self.assertNotIn("corrected_from", named)
        self.assertNotEqual(named.get("near_code"), "921496235655")
        self.assertEqual(len(inventory.spools), before[1])

    def test_december_box_colors(self):
        inventory = Inventory()
        before = (len(inventory.products), len(inventory.spools))
        boxes = [
            (
                "921495235855",
                "PLA+2.0瓷白色C\n921495235855\nF-SL-PLA-PLA+2-CM-1-RS_B-CD\nSUNLU",
                {"brand": "SUNLU", "material": "PLA", "line": "PLA+ 2.0", "color": "Ceramic White"},
            ),
            (
                "921601856819",
                "oy RY 7 Ca . F\n921601856819",
                {"brand": "SUNLU", "material": "PETG", "line": "PETG", "color": "Sky Blue"},
            ),
            (
                "921250706304",
                "| PLA-META & ¥#C-1KG | IN OF EAT 上 NU 921250706304 MADE IN CHINA",
                {"brand": "SUNLU", "material": "PLA", "line": "PLA-Meta", "color": "Taro Purple"},
            ),
            (
                "",
                "SUNLU\nPETG Red Ø1.75mm\n05760914A\n1 kg\nPrint Temp: 230-240°C",
                {"brand": "SUNLU", "material": "PETG", "line": "PETG", "color": "Red"},
            ),
            (
                "",
                "SUNLU\nPLA Transparent Mint Ice Ø1.75mm\n00260626E2\n1 kg\nPrint Temp: 200-210°C",
                {"brand": "SUNLU", "material": "PLA", "line": "Translucent PLA", "color": "Mint Ice"},
            ),
        ]
        for code, text, expect in boxes:
            outcome = resolve_label(inventory, self.index, self.products, code=code, text=text)
            self.assertEqual(outcome["status"], "known", text)
            product = outcome["product"]
            for field, value in expect.items():
                self.assertEqual(product[field], value, f"{field} from {text}")
            self.assertNotIn("corrected_from", outcome)
            self.assertNotEqual(outcome.get("near_code"), "921496235655")
            listed = list(outcome.get("matches") or []) + list(outcome.get("other_colors") or [])
            self.assertTrue(all(str(item.get("brand") or "").casefold() == "sunlu" for item in listed))
        chinese = resolve_label(inventory, self.index, self.products, text="SUNLU PETG 天空蓝")
        self.assertEqual(chinese["product"]["color"], "Sky Blue")
        self.assertNotIn("high speed", str(chinese["product"].get("line") or "").casefold())
        purple = resolve_label(inventory, self.index, self.products, text="SUNLU PLA-META 香芋紫")
        self.assertEqual(purple["product"]["color"], "Taro Purple")
        self.assertEqual(purple["product"]["line"], "PLA-Meta")
        white = resolve_label(inventory, self.index, self.products, text="SUNLU PLA+2.0 瓷白色")
        self.assertEqual(white["product"]["color"], "Ceramic White")
        self.assertEqual(white["product"]["line"], "PLA+ 2.0")
        # The red box photo reads "PETG Red" and "Made in China" and misses the
        # SUNLU logo. The logo is on the box, not required on the sticker.
        photographed_red = resolve_label(
            inventory,
            self.index,
            self.products,
            text="人 最 PETG Red 91750\nMADE IN CHINA\nPrine Temp 230-240°C 60 -100mmys\nPrt Teme 240-2601 100-200mms\n",
        )
        self.assertEqual(photographed_red["status"], "known")
        self.assertEqual(photographed_red["product"]["brand"], "SUNLU")
        self.assertEqual(photographed_red["product"]["material"], "PETG")
        self.assertEqual(photographed_red["product"]["color"], "Red")
        self.assertNotEqual(photographed_red.get("code"), "2402601100200")
        self.assertNotEqual(photographed_red["product"].get("barcode"), "2402601100200")
        photographed_mint = resolve_label(
            inventory,
            self.index,
            self.products,
            text="PLA Transparent Mint Ice  @1.75mn\n00260626E2 1kg\nPrint Temp 200-210°C\nSUNLU",
        )
        self.assertEqual(photographed_mint["product"]["brand"], "SUNLU")
        self.assertEqual(photographed_mint["product"]["material"], "PLA")
        self.assertEqual(photographed_mint["product"]["color"], "Mint Ice")
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)

    def test_one_digit_off_a_mapped_sunlu_code_shows_that_product(self):
        inventory = Inventory()
        outcome = resolve_label(inventory, self.index, self.products, code="921743394409", text="ocr garbage RE only")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "catalog")
        self.assertEqual(outcome["corrected_from"], "921743394409")
        self.assertEqual(outcome["near_code"], "921743394408")
        self.assertEqual(outcome["product"]["brand"], "SUNLU")
        self.assertEqual(outcome["product"]["color"], "Transparent Blue")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(len(inventory.spools), 0)
        self.assertEqual(len(inventory.products), 0)

    def test_mint_petg_label_is_that_sunlu_and_not_other_filaments(self):
        inventory = Inventory()
        pla = inventory.add_product(
            {
                "barcode": "X00PLAGREEN",
                "brand": "SUNLU",
                "line": "PLA",
                "material": "PLA",
                "color": "Green",
                "nominal_weight": 1000,
            }
        )
        inventory.add_spool(pla["id"], 1000)
        other = inventory.add_product(
            {
                "barcode": "X00PETGWHITE",
                "brand": "SUNLU",
                "line": "PETG",
                "material": "PETG",
                "color": "White",
                "nominal_weight": 1000,
            }
        )
        inventory.add_spool(other["id"], 1000)
        inventory.add_product(
            {
                "barcode": "X00OTHERPETG",
                "brand": "FilamentPM",
                "line": "PETG",
                "material": "PETG",
                "color": "Mint Green",
                "nominal_weight": 1000,
            }
        )
        text = "SUNLU\nPETG薄荷绿色C-1KG\n921601839408\nF-SL-PETG-PETG-MG-1-RS_B-CD\nMADE IN CHINA"
        before = (len(inventory.products), len(inventory.spools))
        outcome = resolve_label(inventory, self.index, self.products, code="921601839408", text=text)
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "catalog")
        self.assertEqual(outcome["product"]["brand"], "SUNLU")
        self.assertEqual(outcome["product"]["material"], "PETG")
        self.assertEqual(outcome["product"]["color"], "Mint Green")
        self.assertEqual(outcome["product"]["line"], "PETG")
        self.assertEqual(outcome["parsed"]["color"], "Mint Green")
        self.assertEqual(outcome.get("matches") or [], [])
        self.assertNotIn("PLA", [item.get("material") for item in outcome.get("other_colors") or []])
        self.assertTrue(all(item.get("brand", "").casefold() == "sunlu" and item.get("material") == "PETG" for item in outcome.get("other_colors") or []))
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)
        self.assertIsNone(inventory.find_product_by_barcode("921601839408"))

        missed = resolve_label(
            inventory,
            self.index,
            self.products,
            code="880000111222",
            text="SUNLU PETG 薄荷绿色",
        )
        listed = list(missed.get("matches") or []) + list(missed.get("alternates") or [])
        if isinstance(missed.get("other_colors"), list):
            listed.extend(missed["other_colors"])
        if missed.get("product"):
            listed.append(missed["product"])
        self.assertTrue(listed)
        self.assertTrue(all(str(item.get("brand") or "").casefold() == "sunlu" for item in listed))
        self.assertTrue(all(str(item.get("material") or "").upper() == "PETG" for item in listed))
        self.assertNotIn("PLA", {str(item.get("material") or "").upper() for item in listed})
        self.assertNotIn("FilamentPM", {str(item.get("brand") or "") for item in listed})
        self.assertFalse(label_consistent(pla, "SUNLU", "PETG"))
        self.assertTrue(label_consistent(other, "SUNLU", "PETG"))
        ocr = resolve_label(
            inventory,
            self.index,
            self.products,
            code="",
            text="PETGRAREC1KG\n921601839408\nF.SL-PETG-PETG-MG-1-RS_B-CD",
        )
        self.assertEqual(ocr["status"], "known")
        self.assertEqual(ocr["product"]["brand"], "SUNLU")
        self.assertEqual(ocr["product"]["material"], "PETG")
        self.assertEqual(ocr["product"]["color"], "Mint Green")
        self.assertEqual(len(inventory.spools), before[1])

    def test_sakura_petg_box_is_sunlu_and_not_other_brands(self):
        inventory = Inventory()
        sakura = {
            "barcode": "6933582309992",
            "brand": "SUNLU",
            "line": "PETG",
            "material": "PETG",
            "color": "Sakura Pink",
            "color_hex": "#FFB7C5",
            "nominal_weight": 1000,
            "diameter": 1.75,
        }
        decoys = [
            {"brand": "3DJAKE", "line": "PETG", "material": "PETG", "color": "Dark Grey", "barcode": "1111111111111", "nominal_weight": 1000},
            {"brand": "3DO", "line": "PETG", "material": "PETG", "color": "Black", "barcode": "2222222222222", "nominal_weight": 1000},
            {"brand": "3DXTech", "line": "PETG", "material": "PETG", "color": "Blue", "barcode": "3333333333333", "nominal_weight": 1000},
        ]
        for decoy in decoys:
            product = inventory.add_product(decoy)
            inventory.add_spool(product["id"], 1000)
        products = list(self.products) + [sakura, *decoys]
        label = "SUNLU\nPETG樱花粉C-1KG\n921601856393\nF-SL-PETG-PETG-SP-1-RS_B-CD\nMADE IN CHINA"
        before = (len(inventory.products), len(inventory.spools))
        outcome = resolve_label(inventory, self.index, products, code="921601856393", text=label)
        self.assertEqual(outcome["status"], "known")
        self.assertNotEqual(outcome.get("source"), "inventory")
        self.assertEqual(outcome["product"]["brand"], "SUNLU")
        self.assertEqual(outcome["product"]["material"], "PETG")
        self.assertEqual(outcome["product"]["color"], "Sakura Pink")
        self.assertEqual(outcome["parsed"]["color"], "Sakura Pink")
        self.assertEqual(outcome.get("matches") or [], [])
        self.assertFalse(any(str(item.get("brand") or "").casefold() in {"3djake", "3do", "3dxtech"} for item in outcome.get("other_colors") or []))
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)
        self.assertIsNone(inventory.find_product_by_barcode("921601856393"))

        from_chinese = resolve_label(
            inventory, self.index, products, text="SUNLU\nPETG 樱花粉 C-1KG"
        )
        self.assertEqual(from_chinese["product"]["brand"], "SUNLU")
        self.assertEqual(from_chinese["product"]["color"], "Sakura Pink")
        from_segment = resolve_label(
            inventory, self.index, products, code="F-SL-PETG-PETG-SP-1-RS_B-CD"
        )
        self.assertEqual(from_segment["product"]["brand"], "SUNLU")
        self.assertEqual(from_segment["product"]["material"], "PETG")
        self.assertEqual(from_segment["product"]["color"], "Sakura Pink")
        photographed = resolve_label(
            inventory,
            self.index,
            products,
            code="921601856393",
            text="Smaa. Pl\nSea I ETG #t41C-1kG\nSse 921601856393\n=== FSLPETGPETGSP1RS BO",
        )
        self.assertEqual(photographed["status"], "known")
        self.assertEqual(photographed["product"]["brand"], "SUNLU")
        self.assertEqual(photographed["product"]["material"], "PETG")
        self.assertEqual(photographed["product"]["color"], "Sakura Pink")
        self.assertEqual(photographed.get("matches") or [], [])
        self.assertEqual(len(inventory.spools), before[1])

    def test_inr_win_garbage_is_unread_and_lists_no_brand(self):
        inventory = Inventory()
        for brand, color in (("3DJAKE", "Dark Grey"), ("3DO", "Black"), ("3DXTech", "Blue Frost")):
            product = inventory.add_product(
                {
                    "barcode": f"X00{brand[:3]}",
                    "brand": brand,
                    "line": "PETG",
                    "material": "PETG",
                    "color": color,
                    "nominal_weight": 1000,
                }
            )
            inventory.add_spool(product["id"], 1000)
        decoys = [
            {"brand": "3DJAKE", "line": "PETG", "material": "PETG", "color": "Dark Grey", "barcode": "", "nominal_weight": 1000},
            {"brand": "3DO", "line": "PETG", "material": "PETG", "color": "Black", "barcode": "", "nominal_weight": 1000},
            {"brand": "3DXTech", "line": "PETG", "material": "PETG", "color": "Blue Frost", "barcode": "", "nominal_weight": 1000},
        ]
        text = "INR\nWin\n1 oy RY vi\n2% = b x) 5\nhe o£ 5"
        outcome = resolve_label(inventory, self.index, list(self.products) + decoys, text=text)
        self.assertEqual(outcome["status"], "unread")
        self.assertEqual(outcome["matches"], [])
        self.assertNotIn("product", outcome)
        stray = resolve_label(inventory, self.index, list(self.products) + decoys, text=f"{text}\nPETG")
        self.assertEqual(stray["status"], "unread")
        self.assertEqual(stray["matches"], [])
        self.assertNotIn("product", stray)
        self.assertEqual(len(inventory.spools), 3)

    def test_in_stock_codes_open_the_existing_spool(self):
        inventory = Inventory()
        snap = inventory.add_product(
            {
                "barcode": "34158",
                "brand": "Snapmaker",
                "line": "PETG HF",
                "material": "PETG",
                "color": "White",
                "nominal_weight": 1000,
            }
        )
        inventory.add_spool(snap["id"], 1000)
        opened = resolve_label(inventory, self.index, self.products, code="34158")
        self.assertEqual(opened["status"], "known")
        self.assertEqual(opened["source"], "inventory")
        self.assertEqual(opened["product"]["id"], snap["id"])
        self.assertEqual(opened["product"]["barcode"], "34158")

        white = inventory.add_product(
            {
                "barcode": "X0029TMXHV",
                "brand": "Sunlu",
                "line": "High Speed PLA+",
                "material": "PLA",
                "color": "White",
                "nominal_weight": 1000,
            }
        )
        inventory.add_spool(white["id"], 600)
        index = dict(self.index)
        index["6933582314187"] = {
            "barcode": "6933582314187",
            "brand": "SUNLU",
            "line": "High Speed PLA+",
            "material": "PLA",
            "color": "White",
            "nominal_weight": 1000,
        }
        pla = resolve_label(inventory, index, self.products, code="6933582314187")
        self.assertEqual(pla["status"], "known")
        self.assertEqual(pla["source"], "inventory")
        self.assertEqual(pla["product"]["id"], white["id"])
        self.assertIsNone(inventory.find_product_by_barcode("6933582314187"))
        self.assertFalse(any("6933582314187" in (item.get("codes") or []) for item in inventory.products.values()))

    def test_transparent_blue_offers_add_when_no_spool_exists(self):
        inventory = Inventory()
        outcome = resolve_label(inventory, self.index, self.products, code="921743394408")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "catalog")
        self.assertEqual(outcome["product"]["brand"], "SUNLU")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(outcome["product"]["color"], "Transparent Blue")
        self.assertFalse(outcome["product"].get("id"))
        self.assertEqual(len(inventory.spools), 0)

    def test_third_brand_resolves_by_barcode_and_by_name(self):
        inventory = Inventory()
        acme = {
            "barcode": "4006381333993",
            "brand": "Acme",
            "line": "PLA",
            "material": "PLA",
            "color": "Red",
            "color_hex": "#CC2211",
            "nominal_weight": 1000,
            "diameter": 1.75,
        }
        other = {
            "barcode": "4006381333887",
            "brand": "3DJAKE",
            "line": "PLA",
            "material": "PLA",
            "color": "Red",
            "nominal_weight": 1000,
        }
        products = list(self.products) + [acme, other]
        index = dict(self.index)
        index["4006381333993"] = dict(acme)
        index["4006381333887"] = dict(other)
        by_code = resolve_label(inventory, index, products, code="4006381333993")
        self.assertEqual(by_code["status"], "known")
        self.assertEqual(by_code["source"], "catalog")
        self.assertEqual(by_code["product"]["brand"], "Acme")
        self.assertEqual(by_code["product"]["material"], "PLA")
        self.assertEqual(by_code["product"]["color"], "Red")
        by_name = resolve_label(inventory, index, products, text="Acme PLA Red")
        self.assertEqual(by_name["status"], "known")
        self.assertEqual(by_name["product"]["brand"], "Acme")
        self.assertEqual(by_name["product"]["material"], "PLA")
        self.assertEqual(by_name["product"]["color"], "Red")
        self.assertNotEqual(by_name["product"]["brand"], "3DJAKE")
        self.assertEqual(len(inventory.spools), 0)
        owned = inventory.add_product(acme)
        inventory.add_spool(owned["id"], 800)
        again = resolve_label(inventory, index, products, code="4006381333993")
        self.assertEqual(again["source"], "inventory")
        self.assertEqual(again["product"]["id"], owned["id"])


class FilamentTypeTest(unittest.TestCase):
    def test_finish_is_the_shelf_and_the_brand_is_not(self):
        items = [
            {"brand": "Snapmaker", "line": "Matte PLA", "material": "PLA", "color": "Black"},
            {"brand": "Prusa", "line": "Matte PLA", "material": "PLA", "color": "Orange"},
            {"brand": "Snapmaker", "line": "SnapSpeed PLA", "material": "PLA", "color": "White"},
            {"brand": "Sunlu", "line": "PLA Silk", "material": "PLA", "color": "Gold"},
            {"brand": "Snapmaker", "line": "Silk PLA", "material": "PLA", "color": "Red"},
            {"brand": "Snapmaker", "line": "Glow PLA", "material": "PLA", "color": "Green"},
            {"brand": "Snapmaker", "line": "PLA Translucent", "material": "PLA", "color": "Clear"},
            {"brand": "Snapmaker", "line": "PLA-CF", "material": "PLA", "color": "Brown"},
            {"brand": "Snapmaker", "line": "PETG HF", "material": "PETG", "color": "Black"},
            {"brand": "Bambu Lab", "line": "PETG Basic", "material": "PETG", "color": "White"},
            {"brand": "SUNLU", "line": "ABS", "material": "ABS", "color": "Beige"},
        ]
        shelves: dict[str, list[dict[str, str]]] = {}
        for item in items:
            shelves.setdefault(filament_type(item["line"], item["material"]), []).append(item)
        self.assertEqual({item["brand"] for item in shelves["Matte PLA"]}, {"Snapmaker", "Prusa"})
        self.assertEqual({item["brand"] for item in shelves["Silk PLA"]}, {"Sunlu", "Snapmaker"})
        self.assertEqual(shelves["PLA"][0]["line"], "SnapSpeed PLA")
        self.assertEqual(filament_type("Wood PLA", "PLA"), "PLA")
        self.assertEqual(filament_type("PLA SnapSpeed", "PLA"), "PLA")
        self.assertEqual(shelves["Glow PLA"][0]["color"], "Green")
        self.assertEqual(shelves["Translucent PLA"][0]["line"], "PLA Translucent")
        self.assertEqual(shelves["PLA-CF"][0]["line"], "PLA-CF")
        self.assertEqual({item["line"] for item in shelves["PETG HF"]}, {"PETG HF"})
        self.assertEqual(shelves["PETG"][0]["brand"], "Bambu Lab")
        self.assertEqual(shelves["ABS"][0]["brand"], "SUNLU")
        self.assertNotIn("Snapmaker", shelves)
        self.assertNotIn("Sunlu", shelves)

    def test_two_rolls_of_one_product_are_not_two_types(self):
        kind = filament_type("Matte PLA", "PLA")
        self.assertEqual(kind, filament_type("Matte PLA", "PLA"))
        self.assertNotEqual(kind, filament_type("SnapSpeed PLA", "PLA"))


class PhotoSkuTest(unittest.TestCase):
    def test_kraft_boxes_are_snapmaker_and_blue_boxes_are_sunlu(self):
        rows = load_photo_skus()
        self.assertGreaterEqual(len(rows), 40)
        kraft = [row for row in rows if row["carton"] == "kraft"]
        blue = [row for row in rows if row["carton"] == "blue"]
        self.assertTrue(kraft)
        self.assertTrue(blue)
        self.assertTrue(all(row["brand"] == "Snapmaker" for row in kraft))
        self.assertTrue(all(row["brand"] == "Sunlu" for row in blue))
        articles = article_records()
        self.assertTrue(articles)
        self.assertTrue(all(row["brand"] == "Snapmaker" and str(row["barcode"]).startswith("34") for row in articles))
        self.assertIn("34158", {row["barcode"] for row in articles})
        self.assertNotIn("X0012POP2J", {row["barcode"] for row in articles})
        self.assertNotIn("Unknown", {row["brand"] for row in rows})
        self.assertNotIn("Sunlu", {row["brand"] for row in kraft})

    def test_import_is_idempotent_and_keeps_handwritten_grams(self):
        inventory = Inventory()
        first = import_photo_stock(inventory)
        second = import_photo_stock(inventory)
        self.assertEqual(len(first["added"]), len(load_photo_skus()))
        self.assertEqual(second["added"], [])
        self.assertEqual(len(second["skipped"]), len(load_photo_skus()))
        self.assertEqual(len(inventory.spools), len(load_photo_skus()))
        by_barcode = {product["barcode"]: product for product in inventory.products.values()}
        self.assertEqual(by_barcode["34126"]["brand"], "Snapmaker")
        self.assertEqual(by_barcode["34126"]["color"], "Caramel Brown")
        pink = next(spool for spool in inventory.spools.values() if spool["product_id"] == by_barcode["34329"]["id"])
        gray = next(spool for spool in inventory.spools.values() if spool["product_id"] == by_barcode["34229"]["id"])
        matcha = next(spool for spool in inventory.spools.values() if spool["product_id"] == by_barcode["34228"]["id"])
        self.assertEqual(pink["remaining_weight"], 900)
        self.assertEqual(gray["remaining_weight"], 200)
        self.assertEqual(matcha["remaining_weight"], 350)
        self.assertTrue(all(product["brand"] != "Unknown" for product in inventory.products.values()))


class ScanConfirmTests(unittest.TestCase):
    """PLA+ is not PC, a number is not a color, and a confirmed code still wins."""

    def setUp(self):
        self.index = {}
        self.products = []

    def test_pla_plus_and_a_separate_pc_asks_and_does_not_save_as_pc(self):
        text = "SUNLU\nQTY: 1 PC\nPLA+ 2.0 Red\nX00254XZR7"
        outcome = resolve_label(None, self.index, self.products, text=text)
        self.assertEqual(outcome["status"], "confirm")
        self.assertNotEqual(outcome["product"]["material"], "PC")
        self.assertEqual(outcome["product"]["material"], "")
        self.assertEqual(outcome["product"]["color"], "Red")
        self.assertIn("PLA+", outcome["product"]["line"])
        question = outcome["questions"][0]
        self.assertEqual(question["prompt"], "PLA+ oder PC?")
        self.assertIn("PLA+", question["quote"])
        saved = Inventory()
        saved.add_product({
            "brand": "SUNLU",
            "material": "PLA",
            "line": "PLA+ 2.0",
            "color": "Red",
            "nominal_weight": 1000,
            "barcode": "X00254XZR7",
        })
        self.assertEqual(saved.products[next(iter(saved.products))]["material"], "PLA")

    def test_one_pc_stuck_to_a_digit_stays_pla(self):
        outcome = resolve_label(
            None,
            self.index,
            self.products,
            text="SUNLU\nQTY: 1PC\nPLA+ 2.0 Red",
        )
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(outcome["product"]["line"], "PLA+ 2.0")
        self.assertEqual(outcome["product"]["color"], "Red")
        self.assertFalse(outcome.get("questions"))

    def test_clean_pla_plus_red_is_pla(self):
        outcome = resolve_label(None, self.index, self.products, text="SUNLU PLA+ 2.0 Red")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(outcome["product"]["line"], "PLA+ 2.0")
        self.assertEqual(outcome["product"]["color"], "Red")

    def test_numeric_color_is_not_standard_pla_and_can_join_rainbow(self):
        inventory = Inventory({
            "products": {
                "5d24c1ed": {
                    "id": "5d24c1ed",
                    "barcode": "X002KFD6I9",
                    "brand": "SUNLU",
                    "line": "PLA Transparent Rainbow",
                    "material": "PLA",
                    "color": "03",
                    "color_hex": "#B8A8C2",
                    "density": 1.22,
                    "nominal_weight": 1000,
                    "diameter": 1.75,
                    "source": "catalog",
                }
            },
            "spools": {},
        })
        before = dict(inventory.products["5d24c1ed"])
        outcome = resolve_label(
            inventory,
            self.index,
            self.products,
            text="SUNLU\nPLA\n04\nX002KF5015",
        )
        self.assertEqual(outcome["status"], "confirm")
        self.assertNotEqual(outcome["product"]["color"], "04")
        self.assertNotEqual(outcome["product"]["line"], "PLA")
        self.assertNotEqual(outcome["product"].get("kind"), "PLA")
        offer = next(item for item in outcome["questions"] if item["field"] == "line")
        self.assertIn("Rainbow 03", offer["prompt"])
        attached = apply_scan_question(outcome["product"], offer)
        self.assertEqual(attached["line"], "PLA Transparent Rainbow")
        self.assertEqual(attached["color"], "Transparent Rainbow")
        self.assertEqual(attached["variant"], "04")
        self.assertEqual(attached["kind"], "Translucent PLA")
        self.assertEqual(attached["color_hex"], "#B8A8C2")
        self.assertEqual(attached["density"], 1.22)
        self.assertEqual(inventory.products["5d24c1ed"], before)
        named = resolve_label(
            inventory,
            self.index,
            self.products,
            text="SUNLU PLA Transparent Rainbow 04",
        )
        self.assertEqual(named["product"]["color"], "Transparent Rainbow")
        self.assertNotEqual(named["product"]["color"], "04")
        self.assertIn("Rainbow", named["product"]["line"])
        self.assertEqual(named["product"]["variant"], "04")
        blocked = Inventory()
        with self.assertRaises(InventoryError):
            blocked.add_product({
                "brand": "SUNLU",
                "material": "PLA",
                "line": "PLA",
                "color": "04",
                "nominal_weight": 1000,
            })

    def test_brag_and_inr_stay_unread(self):
        brag = resolve_label(
            Inventory(),
            self.index,
            self.products,
            code="Brag",
            text="WIRY SEER TF\nPANEER SATAY Brag noise",
        )
        self.assertEqual(brag["status"], "unread")
        inr = resolve_label(Inventory(), self.index, self.products, text="INR Win")
        self.assertEqual(inr["status"], "unread")

    def test_ceramic_white_code_stays_ceramic_white(self):
        outcome = resolve_label(
            Inventory(),
            self.index,
            self.products,
            code="921495235855",
            text="PLA+2.0瓷白色C\n921495235855\nF-SL-PLA-PLA+2-CM-1-RS_B-CD\nSUNLU",
        )
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["product"]["color"], "Ceramic White")
        self.assertEqual(outcome["product"]["material"], "PLA")
        self.assertEqual(outcome["product"]["line"], "PLA+ 2.0")

    def test_in_stock_code_opens_the_spool(self):
        inventory = Inventory()
        product = inventory.add_product({
            "barcode": "34158",
            "brand": "Snapmaker",
            "material": "PLA",
            "color": "White",
            "nominal_weight": 1000,
            "source": "catalog",
        })
        spool = inventory.add_spool(product["id"], 800)
        outcome = resolve_label(inventory, self.index, self.products, code="34158")
        self.assertEqual(outcome["status"], "known")
        self.assertEqual(outcome["source"], "inventory")
        self.assertEqual(outcome["product"]["id"], product["id"])
        self.assertEqual(spool["remaining_weight"], 800)

    def test_repair_moves_the_two_rows_and_keeps_their_weight(self):
        inventory = Inventory({
            "products": {
                "4ea4e3ff": {
                    "id": "4ea4e3ff",
                    "barcode": "X00254XZR7",
                    "brand": "SUNLU",
                    "line": "PLA+ 2.0",
                    "material": "PC",
                    "color": "Red",
                    "color_hex": "#9E9E9E",
                    "density": 1.24,
                    "nominal_weight": 1000,
                    "diameter": 1.75,
                },
                "21ef511f": {
                    "id": "21ef511f",
                    "barcode": "X002KF5015",
                    "brand": "SUNLU",
                    "line": "PLA",
                    "material": "PLA",
                    "color": "04",
                    "color_hex": "#9E9E9E",
                    "density": 1.24,
                    "nominal_weight": 1000,
                    "diameter": 1.75,
                },
                "5d24c1ed": {
                    "id": "5d24c1ed",
                    "barcode": "X002KFD6I9",
                    "brand": "SUNLU",
                    "line": "PLA Transparent Rainbow",
                    "material": "PLA",
                    "color": "03",
                    "color_hex": "#B8A8C2",
                    "density": 1.22,
                    "nominal_weight": 1000,
                    "diameter": 1.75,
                },
            },
            "spools": {
                "9c1e6e8f": {
                    "id": "9c1e6e8f",
                    "product_id": "4ea4e3ff",
                    "remaining_weight": 1000,
                    "archived": False,
                },
                "99f10750": {
                    "id": "99f10750",
                    "product_id": "21ef511f",
                    "remaining_weight": 1000,
                    "archived": False,
                },
                "other": {
                    "id": "other",
                    "product_id": "5d24c1ed",
                    "remaining_weight": 900,
                    "archived": False,
                },
            },
        })
        self.assertTrue(inventory.repair_known_rows())
        self.assertFalse(inventory.repair_known_rows())
        red = inventory.products["4ea4e3ff"]
        self.assertEqual(red["material"], "PLA")
        self.assertEqual(red["line"], "PLA+ 2.0")
        self.assertEqual(red["color"], "Red")
        self.assertEqual(red["barcode"], "X00254XZR7")
        self.assertEqual(red["color_hex"], "#9E9E9E")
        rainbow = inventory.products["21ef511f"]
        self.assertEqual(rainbow["line"], "PLA Transparent Rainbow")
        self.assertEqual(rainbow["color"], "Transparent Rainbow")
        self.assertEqual(rainbow["variant"], "04")
        self.assertEqual(rainbow["color_hex"], "#B8A8C2")
        self.assertEqual(rainbow["density"], 1.22)
        self.assertEqual(filament_type(rainbow["line"], rainbow["material"]), "Translucent PLA")
        self.assertEqual(spool_name(rainbow), "SUNLU PLA Transparent Rainbow 04")
        self.assertEqual(inventory.spools["9c1e6e8f"]["remaining_weight"], 1000)
        self.assertEqual(inventory.spools["99f10750"]["remaining_weight"], 1000)
        self.assertEqual(inventory.products["5d24c1ed"]["color"], "03")
        self.assertEqual(inventory.spools["other"]["remaining_weight"], 900)

    def test_meter_deduction_is_per_tool_and_does_not_touch_a_live_weight(self):
        deltas = meter_deltas(
            {"T0": 10, "T1": 10, "T2": 10, "T3": 10},
            {"T0": 10, "T1": 10, "T2": 10.5, "T3": 10},
        )
        plan = deduction_plan(deltas, {"T0": None, "T1": None, "T2": "fixture", "T3": None})
        self.assertEqual(plan, [{"tool": "T2", "spool_id": "fixture", "length_mm": 500.0}])
        self.assertEqual(deduction_plan(deltas, {"T2": None}), [])
        inventory = Inventory()
        product = inventory.add_product({
            "brand": "Snapmaker",
            "material": "PLA",
            "line": "PLA-CF",
            "color": "Graphite Gray",
            "nominal_weight": 1000,
            "density": 1.24,
            "diameter": 1.75,
        })
        spool = inventory.add_spool(product["id"], 100)
        product["barcode"] = "34229"
        grams = inventory.grams_from_length(spool["id"], plan[0]["length_mm"])
        self.assertGreater(grams, 0)
        self.assertEqual(spool["remaining_weight"], 100)
        inventory.tool_spools["T2"] = spool["id"]
        lines = warning_lines(
            inventory,
            {"T2": {"material": "PLA-CF", "sku": "34229", "name": "PLA-CF"}},
            200,
        )
        self.assertTrue(any("100" in line and "200" in line for line in lines))
        self.assertFalse(slot_disagrees({"sku": "34229"}, {**product, "barcode": "34229"}))
        self.assertTrue(slot_disagrees({"sku": "34062"}, {**product, "barcode": "34229"}))


if __name__ == "__main__":
    unittest.main()
