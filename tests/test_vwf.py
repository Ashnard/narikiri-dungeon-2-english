"""Variable-width text: the assembler is exact, the block fits, and text is measured the way the game draws it."""
import struct
import unittest

from tools import build
from tools.check_rom import ROOT

import vwf  # tools/ is on sys.path once build is imported
from thumb import AsmError, assemble

# The game's own cursor setter and line-wrap check, transcribed from the ROM.
SET_CURSOR = """
    ldr r3, =0x03000040
    ldrb r2, [r3]
    adds r2, r2, r0
    strb r2, [r3, #4]
    ldrb r0, [r3, #1]
    adds r0, r0, r1
    strb r0, [r3, #5]
    bx lr
"""


class AssemblerTests(unittest.TestCase):
    def test_reassembles_the_original_cursor_setter(self):
        source = (ROOT / "rom/narikiri2.gba").read_bytes()
        code, _ = assemble(SET_CURSOR, 0x08001710)
        self.assertEqual(code, source[0x1710:0x1710 + len(code)])

    def test_known_encodings(self):
        # Expected halfwords from the ARM7TDMI instruction formats.
        cases = {"push {r4-r7, lr}": 0xB5F0, "pop {r0}": 0xBC01, "bx lr": 0x4770, "mov r8, r0": 0x4680,
                 "ldrsb r0, [r5, r0]": 0x5628, "muls r0, r1": 0x4348, "cmp r0, r8": 0x4540, "sub sp, #8": 0xB082,
                 "add r0, sp, #8": 0xA802, "lsls r0, r0, #5": 0x0140, "bics r1, r2": 0x4391,
                 "ldrh r0, [r6]": 0x8830, "str r0, [sp, #4]": 0x9001, "movs r0, r7": 0x1C38, "subs r0, #0x20": 0x3820}
        for text, expected in cases.items():
            self.assertEqual(assemble(text, 0x08000000)[0], struct.pack("<H", expected), text)
        self.assertEqual(assemble("here:\nbl here", 0x08000000)[0], bytes.fromhex("fff7feff"))

    def test_rejects_what_it_cannot_encode(self):
        for text in ("blx r3", "movs r0, #256", "ldr r0, [r1, #2]", "adds r8, r0, r1", "b nowhere", "nop"):
            with self.assertRaises(AsmError, msg=text):
                assemble(text, 0x08000000)


class VariableWidthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.target, cls.log = build.build_image(cls.source, build.TRANSFORMS)

    def test_stubs_jump_into_the_block(self):
        _, labels = vwf.build_block()
        for offset, label in ((vwf.DRAW_TEXT, "draw_text"), (vwf.SET_CURSOR, "set_cursor")):
            code, literal = self.target[offset:offset + 4], struct.unpack_from("<I", self.target, offset + 4)[0]
            self.assertEqual(code, bytes.fromhex("004b1847"))  # ldr r3, [pc]; bx r3
            self.assertEqual(literal, labels[label] | 1)
            self.assertTrue(vwf.FREE[0] <= literal - 0x08000000 < vwf.FREE[1])

    def test_glyphs_fit_their_advance(self):
        advances, rows = vwf.glyphs()
        self.assertEqual((len(advances), len(rows)), (95, 95))
        self.assertEqual(len({advances[ord(digit) - 0x20] for digit in "0123456789"}), 1)
        for ch, advance, cell in zip(vwf.CHARACTERS, advances, rows):
            self.assertEqual(len(cell), 16)
            self.assertTrue(1 < advance <= 12, ch)
            self.assertFalse(any(row >> advance - 1 for row in cell), ch)  # one clear column after every glyph
            self.assertEqual(any(cell), ch != " ", ch)

    def test_wide_font_keeps_symbols_and_kana(self):
        """Typed Japanese names and signs still need these; the kanji after them may hold text (tests/test_script.py)."""
        end = 0x0AC3F4 + 32 * 671
        self.assertEqual(self.target[0x0AC3F4:end], self.source[0x0AC3F4:end])

    def test_wrap(self):
        lines = vwf.wrap("Hey, Caro! The Giant Tree is withering. What did Mint say about the Tenebrous Mines?")
        # Exactly how the emulator broke this text.
        self.assertEqual([line.rstrip() for line, _ in lines],
                         ["Hey, Caro! The Giant Tree is withering.", "What did Mint say about the Tenebrous", "Mines?"])
        self.assertEqual([line for line, _ in vwf.wrap("a\nb")], ["a", "b"])
        self.assertEqual("".join(line for line, _ in vwf.wrap("m" * 60)), "m" * 60)
        self.assertGreater(len(vwf.wrap("m" * 60)), 1)

    def test_padded_numbers_stay_aligned(self):
        end = lambda text: vwf.wrap(text)[0][1]
        self.assertEqual(end("TP: 5"), end("TP:15"))
        self.assertEqual(end("   5"), end("1234"))
        self.assertEqual(end("& 100") - end("&100"), vwf.SPACE)


if __name__ == "__main__":
    unittest.main()
