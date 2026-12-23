"""Codec checks against known strings in the clean AN9J dump."""
import struct
import unittest

from tools import game_text
from tools.check_rom import ROOT


class GameTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = (ROOT / "rom/narikiri2.gba").read_bytes()

    def _string_at_pointer_slot(self, slot):
        target = struct.unpack_from("<I", self.rom, slot)[0] - 0x08000000
        end = self.rom.find(b"\0", target, target + 4096)
        self.assertGreater(end, target, f"no terminator for slot 0x{slot:X}")
        return self.rom[target:end]

    def test_compact_item_names(self):
        cases = {
            0x2B2CC0: "アースブレイド",
            0x2B2CD4: "アーチェのリボン",
            0x2B2CFC: "アクアマント",
            0x2B2D10: "あじむしゃのあかし",
        }
        for slot, expected in cases.items():
            raw = self._string_at_pointer_slot(slot)
            self.assertEqual(game_text.decode_any(self.rom, raw), ("compact", expected), hex(slot))

    def test_full_text_and_controls(self):
        self.assertEqual(game_text.decode_full("テスト\n%0t%lデータ%k".encode("cp932")), "テスト\n%0t%lデータ%k")
        self.assertEqual(game_text.decode_full(b"a\x01b"), "a[01]b")

    def test_compact_mode_switch(self):
        raw = self._string_at_pointer_slot(0x2B2CD4)
        self.assertIn(0x12, raw)
        self.assertEqual(game_text.decode_compact(self.rom, raw), "アーチェのリボン")


if __name__ == "__main__":
    unittest.main()
