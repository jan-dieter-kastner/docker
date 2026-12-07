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
    build_catalog,
    build_index,
    filament_type,
    label_consistent,
    lookup_item,
    resolve_label,
    search_products,
)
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
        self.assertEqual(several["status"], "candidates")
        self.assertGreaterEqual(len(several["matches"]), 2)
        self.assertTrue(all(item.get("id") for item in several["matches"]))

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

    def test_misread_sunlu_code_is_a_near_miss_not_the_shelf(self):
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
        self.assertEqual(outcome["status"], "unknown")
        self.assertEqual(outcome["code"], "921495235855")
        self.assertEqual(outcome["near_code"], "921496235655")
        self.assertEqual(outcome["near_distance"], 2)
        self.assertEqual(outcome["matches"], [])
        self.assertFalse(outcome["text_useful"])
        self.assertNotIn("product", outcome)
        self.assertEqual((len(inventory.products), len(inventory.spools)), before)
        self.assertIsNone(inventory.find_product_by_barcode("921495235855"))
        self.assertFalse(any(item.get("codes") for item in inventory.products.values()))
        neighbor = nearest_code("921495235855", ["921496235655", "921743394408", "921576217139"])
        self.assertEqual(neighbor, ("921496235655", 2))
        self.assertEqual(stored_identifier("Brag"), "")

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


if __name__ == "__main__":
    unittest.main()
