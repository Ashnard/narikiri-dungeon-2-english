"""Inventory sanity checks for the Phase 1 candidate scan."""
import unittest

from tools import inventory
from tools.check_rom import ROOT


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = inventory.scan((ROOT / "rom/narikiri2.gba").read_bytes())
        cls.by_target = {row["target"]: row for row in cls.rows}

    def test_plausible_population(self):
        # Includes punctuation-only lines ("……", "！？", "『』") since Phase 1A.
        self.assertEqual(len(self.rows), 9716)
        kinds = {kind: sum(1 for row in self.rows if row["kind"] == kind) for kind in ("full", "compact")}
        self.assertEqual(kinds, {"full": 7578, "compact": 2138})
        self.assertTrue(all(0x280000 <= row["target"] < 0x380000 or row["target"] in inventory.OUTSIDE_BAND for row in self.rows))

    def test_known_compact_item(self):
        # Pointer slot 0x2B2CFC (item record 4's name) points at 0x2B56EC.
        row = self.by_target[0x2B56EC]
        self.assertEqual(row["kind"], "compact")
        self.assertEqual(row["jp"], "アクアマント")

    def test_known_full_dialogue(self):
        row = self.by_target[0x305064]
        self.assertEqual(row["kind"], "full")
        self.assertTrue(row["jp"].startswith("何故だ？\nお前たちは何の為に戦う？@P"))


if __name__ == "__main__":
    unittest.main()
