"""All three baked-graphics resource tables decode against the clean dump."""
import unittest

from tools import resources
from tools.check_rom import ROOT


class ResourceTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.entries = resources.all_entries(cls.rom)

    def test_table_counts(self):
        self.assertEqual([(base, len(resources.table_entries(self.rom, base))) for base, _ in resources.TABLES],
                         [(0x3768F8, 20), (0x380F08, 135), (0x3A7ADC, 87)])
        self.assertEqual(len(self.entries), 242)

    def test_all_242_entries_classify(self):
        compressed = raw = 0
        for pos, entry in enumerate(self.entries):
            end = resources.resource_end(self.rom, self.entries, pos)
            if resources.is_compressed(self.rom, entry["start"]):
                parsed = resources.read_resource(self.rom, entry["start"], end)
                self.assertGreater(parsed["size"], 0, hex(entry["start"]))
                compressed += 1
            else:
                parsed = resources.read_resource(self.rom, entry["start"], end)
                self.assertEqual(parsed["kind"], "raw")
                self.assertIn(parsed["size"], (32, 64, 128, 320, 512), (hex(entry["start"]), parsed["size"]))
                raw += 1
        self.assertEqual((compressed, raw), (229, 13))

    def test_title_entry_18_namco_logo(self):
        entry = resources.table_entries(self.rom, 0x3768F8)[18]
        parsed = resources.read_resource(self.rom, entry["start"])
        self.assertEqual((entry["start"], parsed["kind"], parsed["size"]), (0x37FC34, "rl", 1440))


if __name__ == "__main__":
    unittest.main()
