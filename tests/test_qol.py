"""Optional patch: it only adds to the normal one, and every outfit has a counterpart to trade for."""
import unittest

from tools import build
from tools.check_rom import ROOT

import qol  # tools/ is on sys.path once build is imported
import vwf

JOBS = 0x2B580C  # 64 bytes an outfit; +11 has bit 7 set for a boy's outfit


class OptionalPatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.normal, _ = build.build_image(cls.source, build.TRANSFORMS)
        cls.target, cls.log = build.build_image(cls.source, build.QOL_TRANSFORMS)

    def test_normal_patch_has_none_of_it(self):
        self.assertNotIn(qol.apply, build.TRANSFORMS)
        self.assertFalse(any(self.normal[qol.BLOCK[0]:qol.BLOCK[1]]))
        for offset, original, _ in qol.PATCHES:
            original = bytes.fromhex(original)
            self.assertEqual(self.normal[offset:offset + len(original)], original, hex(offset))

    def test_differs_only_where_it_says(self):
        allowed = set(range(*qol.BLOCK)) | set(range(*qol.NEAR)) | set(range(qol.CHOICES_LITERAL, qol.CHOICES_LITERAL + 4))
        for offset, original, _ in qol.PATCHES:
            allowed |= set(range(offset, offset + len(original) // 2))
        changed = {at for at in range(0, len(self.target), 4096)
                   if self.target[at:at + 4096] != self.normal[at:at + 4096]}
        differing = {at for page in changed for at in range(page, page + 4096) if self.target[at] != self.normal[at]}
        self.assertTrue(differing)
        self.assertLessEqual(differing, allowed)

    def test_speed_and_battle_odds_change_together(self):
        for offset in (0x7DAC4, 0x7F8B2):  # beq becomes bne, same destination
            self.assertEqual(self.normal[offset + 1], 0xD0)
            self.assertEqual(self.target[offset + 1], 0xD1)
            self.assertEqual(self.target[offset], self.normal[offset])

    def test_surprise_attacks_while_running(self):
        """Three limits in ascending order share out the numbers 0 to 127."""
        def shares(rom):
            for at, opcode in ((0x7F8C2, 0x2C), (0x7F8D4, 0x2C), (0x7F8DC, 0x2C)):
                self.assertEqual(rom[at + 1], opcode)  # cmp r4, #limit
            behind, both, far = rom[0x7F8C2], rom[0x7F8D4], rom[0x7F8DC]
            return behind + 1, both - behind, far - both

        self.assertEqual(shares(self.normal), (38, 38, 13))
        self.assertEqual(shares(self.target), (16, 16, 13))
        self.assertEqual(self.target[0x7F8E2:0x7F8E4], self.source[0x7F8E2:0x7F8E4])  # walking

    def test_counterparts(self):
        table = qol.counterparts()
        self.assertEqual(len(table), qol.OUTFITS)
        boy = lambda number: self.source[JOBS + 64 * number + 11] >> 7
        same = set()
        for number in range(1, qol.OUTFITS):
            other = table[number]
            self.assertNotEqual(other, number)
            self.assertEqual(table[other], number)
            if boy(number) == boy(other):
                same.add(number)
        self.assertEqual(same, {164, 165, 166, 170})  # the girls' outfits left over

    def test_messages_fit_the_box(self):
        for text in qol.TEXTS.values():
            self.assertLessEqual(len(vwf.wrap(text.replace("%l", ""))), 2, text)


if __name__ == "__main__":
    unittest.main()
